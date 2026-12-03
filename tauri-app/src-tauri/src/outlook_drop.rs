use std::collections::HashMap;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::ipc::Response;
use tauri::State;

/// Maximum age for an unclaimed in-memory staged drop before automatic eviction.
const STAGED_DROP_TTL: Duration = Duration::from_secs(300);

/// Maximum size for a single extracted virtual file (50 MiB).
#[cfg(target_os = "windows")]
const MAX_VIRTUAL_FILE_BYTES: usize = 50 * 1024 * 1024;

/// Maximum number of virtual files extracted in a single drop operation.
#[cfg(target_os = "windows")]
const MAX_VIRTUAL_FILES_PER_DROP: usize = 20;

struct StagedDropEntry {
    bytes: Vec<u8>,
    created_at: Instant,
}

/// Thread-safe, short-lived in-memory buffer for files extracted from native
/// Windows OLE drops (such as Classic Outlook `.msg` virtual items and
/// attachments). Passing only lightweight metadata over Tauri events and
/// letting the frontend claim raw bytes via `take_dropped_file` keeps
/// `IDropTarget::Drop` instant and avoids writing client PII to disk.
#[derive(Default)]
pub struct StagedDropStore {
    next_id: AtomicU64,
    entries: Mutex<HashMap<String, StagedDropEntry>>,
}

impl StagedDropStore {
    pub fn new() -> Self {
        Self::default()
    }

    #[cfg(any(target_os = "windows", test))]
    pub fn insert(&self, bytes: Vec<u8>) -> String {
        let now = Instant::now();
        let seq = self.next_id.fetch_add(1, Ordering::Relaxed) + 1;
        let id = format!("drop-{seq}");

        if let Ok(mut map) = self.entries.lock() {
            map.retain(|_, entry| now.duration_since(entry.created_at) < STAGED_DROP_TTL);
            map.insert(
                id.clone(),
                StagedDropEntry {
                    bytes,
                    created_at: now,
                },
            );
        }

        id
    }

    pub fn take(&self, id: &str) -> Option<Vec<u8>> {
        let now = Instant::now();
        let mut map = self.entries.lock().ok()?;
        map.retain(|_, entry| now.duration_since(entry.created_at) < STAGED_DROP_TTL);
        map.remove(id).map(|entry| entry.bytes)
    }
}

/// Claim the raw bytes of a native OLE-dropped file previously announced by
/// the `insure://native-file-drop` event.
#[tauri::command]
pub fn take_dropped_file(
    store: State<'_, StagedDropStore>,
    id: String,
) -> Result<Response, String> {
    let bytes = store
        .take(&id)
        .ok_or_else(|| "Dropped file is no longer available. Please drag it again.".to_string())?;
    Ok(Response::new(bytes))
}

#[cfg(target_os = "windows")]
mod win_impl {
    use std::cell::RefCell;
    use std::collections::HashMap;
    use std::ffi::c_void;
    use std::ptr;
    use std::sync::Mutex;

    use serde::Serialize;
    use tauri::{AppHandle, Emitter, Manager, WebviewWindow};
    use windows::core::{implement, w, Interface, Ref, Result as WinResult};
    use windows::Win32::Foundation::{HGLOBAL, HWND, LPARAM, POINT, POINTL};
    use windows::Win32::Graphics::Gdi::ScreenToClient;
    use windows::Win32::System::Com::StructuredStorage::{
        CreateILockBytesOnHGlobal, GetHGlobalFromILockBytes, ILockBytes, IStorage,
        StgCreateDocfileOnILockBytes,
    };
    use windows::Win32::System::Com::{
        IDataObject, IStream, DVASPECT_CONTENT, FORMATETC, STATFLAG_NONAME, STATSTG, STGC_DEFAULT,
        STGMEDIUM, STGM_CREATE, STGM_READWRITE, STGM_SHARE_EXCLUSIVE, STREAM_SEEK_SET,
        TYMED_HGLOBAL, TYMED_ISTORAGE, TYMED_ISTREAM,
    };
    use windows::Win32::System::DataExchange::RegisterClipboardFormatW;
    use windows::Win32::System::Memory::{GlobalLock, GlobalSize, GlobalUnlock};
    use windows::Win32::System::Ole::{
        IDropTarget, IDropTarget_Impl, RegisterDragDrop, ReleaseStgMedium, RevokeDragDrop,
        CF_HDROP, DROPEFFECT, DROPEFFECT_COPY, DROPEFFECT_NONE,
    };
    use windows::Win32::System::SystemServices::MODIFIERKEYS_FLAGS;
    use windows::Win32::UI::Shell::{
        FD_ATTRIBUTES, FILEDESCRIPTORA, FILEDESCRIPTORW, FILEGROUPDESCRIPTORA,
        FILEGROUPDESCRIPTORW,
    };
    use windows::Win32::UI::WindowsAndMessaging::{EnumChildWindows, GetPropW, IsWindow};
    use windows_core::BOOL;

    use super::{StagedDropStore, MAX_VIRTUAL_FILES_PER_DROP, MAX_VIRTUAL_FILE_BYTES};

    const FILE_ATTRIBUTE_DIRECTORY: u32 = 0x10;

    /// Event names emitted to the WebView frontend.
    const EVENT_NATIVE_DRAG_ENTER: &str = "insure://native-drag-enter";
    const EVENT_NATIVE_DRAG_LEAVE: &str = "insure://native-drag-leave";
    const EVENT_NATIVE_FILE_DROP: &str = "insure://native-file-drop";

    #[derive(Serialize, Clone)]
    #[serde(rename_all = "camelCase")]
    struct NativeDragEnterPayload {
        filenames: Vec<String>,
        x: i32,
        y: i32,
    }

    #[derive(Serialize, Clone)]
    #[serde(rename_all = "camelCase")]
    struct NativeDroppedFileMeta {
        id: String,
        file_name: String,
        size: usize,
    }

    #[derive(Serialize, Clone)]
    #[serde(rename_all = "camelCase")]
    struct NativeFileDropPayload {
        files: Vec<NativeDroppedFileMeta>,
        x: i32,
        y: i32,
    }

    /// Keeps our `IDropTarget` wrappers registered on active WebView2 HWNDs
    /// so we never double-wrap the same HWND across page reloads.
    ///
    /// Note: `IDropTarget` pointers are only ever touched on the UI (STA) thread
    /// via `run_on_main_thread`; wrapping the raw pointer token (`isize`) lets
    /// us track hooked HWNDs safely in Tauri managed state while OLE itself
    /// holds the COM reference to the registered `IDropTarget`.
    #[derive(Default)]
    pub struct HookedHwndRegistry {
        hooked: Mutex<HashMap<isize, ()>>,
    }

    impl HookedHwndRegistry {
        pub fn new() -> Self {
            Self::default()
        }

        fn prune_dead(&self) {
            if let Ok(mut map) = self.hooked.lock() {
                map.retain(|&raw_hwnd, _| {
                    let hwnd = HWND(raw_hwnd as *mut c_void);
                    unsafe { IsWindow(Some(hwnd)).as_bool() }
                });
            }
        }

        fn contains(&self, hwnd: HWND) -> bool {
            self.hooked
                .lock()
                .map(|m| m.contains_key(&(hwnd.0 as isize)))
                .unwrap_or(false)
        }

        fn insert(&self, hwnd: HWND) {
            if let Ok(mut map) = self.hooked.lock() {
                map.insert(hwnd.0 as isize, ());
            }
        }
    }

    /// RAII guard guaranteeing `ReleaseStgMedium` is always called.
    struct StgMediumGuard(STGMEDIUM);

    impl Drop for StgMediumGuard {
        fn drop(&mut self) {
            unsafe {
                ReleaseStgMedium(&mut self.0);
            }
        }
    }

    #[derive(Clone, Debug)]
    struct VirtualFileEntry {
        index: usize,
        name: String,
    }

    struct ClipboardFormats {
        file_descriptor_w: u16,
        file_descriptor_a: u16,
        file_contents: u16,
    }

    impl ClipboardFormats {
        fn register() -> Self {
            unsafe {
                Self {
                    file_descriptor_w: RegisterClipboardFormatW(w!("FileGroupDescriptorW")) as u16,
                    file_descriptor_a: RegisterClipboardFormatW(w!("FileGroupDescriptor")) as u16,
                    file_contents: RegisterClipboardFormatW(w!("FileContents")) as u16,
                }
            }
        }
    }

    fn has_cf_hdrop(data_obj: &IDataObject) -> bool {
        let fmt = FORMATETC {
            cfFormat: CF_HDROP.0,
            ptd: ptr::null_mut(),
            dwAspect: DVASPECT_CONTENT.0,
            lindex: -1,
            tymed: TYMED_HGLOBAL.0 as u32,
        };
        unsafe { data_obj.QueryGetData(&fmt).is_ok() }
    }

    fn read_virtual_files_wide(
        data_obj: &IDataObject,
        cf_descriptor_w: u16,
    ) -> Option<Vec<VirtualFileEntry>> {
        if cf_descriptor_w == 0 {
            return None;
        }
        let fmt = FORMATETC {
            cfFormat: cf_descriptor_w,
            ptd: ptr::null_mut(),
            dwAspect: DVASPECT_CONTENT.0,
            lindex: -1,
            tymed: TYMED_HGLOBAL.0 as u32,
        };
        let medium = unsafe { data_obj.GetData(&fmt).ok()? };
        let guard = StgMediumGuard(medium);
        if guard.0.tymed != TYMED_HGLOBAL.0 as u32 {
            return None;
        }

        let hglobal = unsafe { guard.0.u.hGlobal };
        let locked = unsafe { GlobalLock(hglobal) };
        if locked.is_null() {
            return None;
        }

        let result = (|| {
            let total_size = unsafe { GlobalSize(hglobal) };
            if total_size < std::mem::size_of::<u32>() {
                return None;
            }
            let fgd = locked as *const FILEGROUPDESCRIPTORW;
            let count = unsafe { (*fgd).cItems } as usize;
            if count == 0 {
                return None;
            }

            let header_size = std::mem::offset_of!(FILEGROUPDESCRIPTORW, fgd);
            let descriptor_size = std::mem::size_of::<FILEDESCRIPTORW>();
            let max_fit = total_size.saturating_sub(header_size) / descriptor_size;
            let safe_count = count.min(max_fit).min(MAX_VIRTUAL_FILES_PER_DROP);

            let descriptors_ptr = unsafe { std::ptr::addr_of!((*fgd).fgd) as *const FILEDESCRIPTORW };
            let mut entries = Vec::with_capacity(safe_count);

            for i in 0..safe_count {
                let desc = unsafe { ptr::read_unaligned(descriptors_ptr.add(i)) };
                let is_dir = (desc.dwFlags & (FD_ATTRIBUTES.0 as u32)) != 0
                    && (desc.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
                if is_dir {
                    continue;
                }
                let raw_name = desc.cFileName;
                let nul_pos = raw_name
                    .iter()
                    .position(|&c| c == 0)
                    .unwrap_or(raw_name.len());
                let name = String::from_utf16_lossy(&raw_name[..nul_pos])
                    .trim()
                    .to_string();
                if !name.is_empty() {
                    entries.push(VirtualFileEntry { index: i, name });
                }
            }

            if entries.is_empty() {
                None
            } else {
                Some(entries)
            }
        })();

        let _ = unsafe { GlobalUnlock(hglobal) };
        result
    }

    fn read_virtual_files_ansi(
        data_obj: &IDataObject,
        cf_descriptor_a: u16,
    ) -> Option<Vec<VirtualFileEntry>> {
        if cf_descriptor_a == 0 {
            return None;
        }
        let fmt = FORMATETC {
            cfFormat: cf_descriptor_a,
            ptd: ptr::null_mut(),
            dwAspect: DVASPECT_CONTENT.0,
            lindex: -1,
            tymed: TYMED_HGLOBAL.0 as u32,
        };
        let medium = unsafe { data_obj.GetData(&fmt).ok()? };
        let guard = StgMediumGuard(medium);
        if guard.0.tymed != TYMED_HGLOBAL.0 as u32 {
            return None;
        }

        let hglobal = unsafe { guard.0.u.hGlobal };
        let locked = unsafe { GlobalLock(hglobal) };
        if locked.is_null() {
            return None;
        }

        let result = (|| {
            let total_size = unsafe { GlobalSize(hglobal) };
            if total_size < std::mem::size_of::<u32>() {
                return None;
            }
            let fgd = locked as *const FILEGROUPDESCRIPTORA;
            let count = unsafe { (*fgd).cItems } as usize;
            if count == 0 {
                return None;
            }

            let header_size = std::mem::offset_of!(FILEGROUPDESCRIPTORA, fgd);
            let descriptor_size = std::mem::size_of::<FILEDESCRIPTORA>();
            let max_fit = total_size.saturating_sub(header_size) / descriptor_size;
            let safe_count = count.min(max_fit).min(MAX_VIRTUAL_FILES_PER_DROP);

            let descriptors_ptr = unsafe { std::ptr::addr_of!((*fgd).fgd) as *const FILEDESCRIPTORA };
            let mut entries = Vec::with_capacity(safe_count);

            for i in 0..safe_count {
                let desc = unsafe { ptr::read_unaligned(descriptors_ptr.add(i)) };
                let is_dir = (desc.dwFlags & (FD_ATTRIBUTES.0 as u32)) != 0
                    && (desc.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) != 0;
                if is_dir {
                    continue;
                }
                let raw_name: Vec<u8> = desc
                    .cFileName
                    .iter()
                    .take_while(|&&c| c != 0)
                    .map(|&c| c as u8)
                    .collect();
                let name = String::from_utf8_lossy(&raw_name).trim().to_string();
                if !name.is_empty() {
                    entries.push(VirtualFileEntry { index: i, name });
                }
            }

            if entries.is_empty() {
                None
            } else {
                Some(entries)
            }
        })();

        let _ = unsafe { GlobalUnlock(hglobal) };
        result
    }

    fn read_virtual_files(
        data_obj: &IDataObject,
        formats: &ClipboardFormats,
    ) -> Option<Vec<VirtualFileEntry>> {
        read_virtual_files_wide(data_obj, formats.file_descriptor_w)
            .or_else(|| read_virtual_files_ansi(data_obj, formats.file_descriptor_a))
    }

    fn read_istream_bytes(stream: &IStream) -> Result<Vec<u8>, String> {
        // Rewind stream in case the source left the seek pointer non-zero.
        let _ = unsafe { stream.Seek(0, STREAM_SEEK_SET, None) };

        let mut out = Vec::new();
        let mut buf = vec![0u8; 64 * 1024];
        loop {
            let mut read = 0u32;
            let hr = unsafe { stream.Read(buf.as_mut_ptr() as *mut c_void, buf.len() as u32, Some(&mut read)) };
            if hr.is_err() {
                return Err(format!("IStream::Read failed: {hr:?}"));
            }
            if read == 0 {
                break;
            }
            let n = read as usize;
            if out.len().saturating_add(n) > MAX_VIRTUAL_FILE_BYTES {
                return Err("Dropped file exceeds 50 MB size limit.".to_string());
            }
            out.extend_from_slice(&buf[..n]);
        }
        Ok(out)
    }

    fn read_istorage_bytes(src_storage: &IStorage) -> Result<Vec<u8>, String> {
        unsafe {
            let lock_bytes: ILockBytes = CreateILockBytesOnHGlobal(None, true)
                .map_err(|e| format!("CreateILockBytesOnHGlobal failed: {e}"))?;

            let dest_storage: IStorage = StgCreateDocfileOnILockBytes(
                &lock_bytes,
                STGM_CREATE | STGM_READWRITE | STGM_SHARE_EXCLUSIVE,
                0,
            )
            .map_err(|e| format!("StgCreateDocfileOnILockBytes failed: {e}"))?;

            src_storage
                .CopyTo(None, None, &dest_storage)
                .map_err(|e| format!("IStorage::CopyTo failed: {e}"))?;

            dest_storage
                .Commit(STGC_DEFAULT.0 as u32)
                .map_err(|e| format!("IStorage::Commit failed: {e}"))?;

            // Release dest_storage so all compound-file headers/sectors flush into lock_bytes.
            drop(dest_storage);

            let mut stat = STATSTG::default();
            lock_bytes
                .Stat(&mut stat, STATFLAG_NONAME.0 as u32)
                .map_err(|e| format!("ILockBytes::Stat failed: {e}"))?;
            let exact_size = stat.cbSize as usize;
            if exact_size == 0 {
                return Err("Extracted Outlook storage was empty.".to_string());
            }
            if exact_size > MAX_VIRTUAL_FILE_BYTES {
                return Err("Dropped email exceeds 50 MB size limit.".to_string());
            }

            let hglobal = GetHGlobalFromILockBytes(&lock_bytes)
                .map_err(|e| format!("GetHGlobalFromILockBytes failed: {e}"))?;
            let alloc_size = GlobalSize(hglobal);
            let copy_len = exact_size.min(alloc_size);

            let ptr = GlobalLock(hglobal) as *const u8;
            if ptr.is_null() {
                return Err("GlobalLock failed on Outlook compound file buffer.".to_string());
            }
            let bytes = std::slice::from_raw_parts(ptr, copy_len).to_vec();
            let _ = GlobalUnlock(hglobal);
            Ok(bytes)
        }
    }

    fn read_hglobal_bytes(hglobal: HGLOBAL) -> Result<Vec<u8>, String> {
        unsafe {
            let size = GlobalSize(hglobal);
            if size == 0 {
                return Err("Dropped HGLOBAL buffer was empty.".to_string());
            }
            if size > MAX_VIRTUAL_FILE_BYTES {
                return Err("Dropped file exceeds 50 MB size limit.".to_string());
            }
            let ptr = GlobalLock(hglobal) as *const u8;
            if ptr.is_null() {
                return Err("GlobalLock failed on dropped HGLOBAL.".to_string());
            }
            let bytes = std::slice::from_raw_parts(ptr, size).to_vec();
            let _ = GlobalUnlock(hglobal);
            Ok(bytes)
        }
    }

    fn extract_file_contents(
        data_obj: &IDataObject,
        cf_file_contents: u16,
        index: usize,
    ) -> Result<Vec<u8>, String> {
        // Try combined tymed first, then individual media types because some
        // Outlook builds reject combined flags on `FileContents`.
        let tymed_attempts = [
            (TYMED_ISTREAM.0 | TYMED_ISTORAGE.0 | TYMED_HGLOBAL.0) as u32,
            TYMED_ISTORAGE.0 as u32,
            TYMED_ISTREAM.0 as u32,
            TYMED_HGLOBAL.0 as u32,
        ];

        let mut last_err = String::from("FileContents format unavailable");
        for tymed in tymed_attempts {
            let fmt = FORMATETC {
                cfFormat: cf_file_contents,
                ptd: ptr::null_mut(),
                dwAspect: DVASPECT_CONTENT.0,
                lindex: index as i32,
                tymed,
            };
            match unsafe { data_obj.GetData(&fmt) } {
                Ok(medium) => {
                    let guard = StgMediumGuard(medium);
                    let got_tymed = guard.0.tymed;
                    if got_tymed == TYMED_ISTORAGE.0 as u32 {
                        let storage_opt = unsafe { &*guard.0.u.pstg };
                        let storage = storage_opt
                            .as_ref()
                            .ok_or_else(|| "Null IStorage in FileContents".to_string())?;
                        return read_istorage_bytes(storage);
                    } else if got_tymed == TYMED_ISTREAM.0 as u32 {
                        let stream_opt = unsafe { &*guard.0.u.pstm };
                        let stream = stream_opt
                            .as_ref()
                            .ok_or_else(|| "Null IStream in FileContents".to_string())?;
                        return read_istream_bytes(stream);
                    } else if got_tymed == TYMED_HGLOBAL.0 as u32 {
                        let hglobal = unsafe { guard.0.u.hGlobal };
                        return read_hglobal_bytes(hglobal);
                    } else {
                        last_err = format!("Unsupported STGMEDIUM tymed: {got_tymed}");
                    }
                }
                Err(e) => {
                    last_err = format!("GetData(FileContents, idx={index}, tymed={tymed}): {e}");
                }
            }
        }
        Err(last_err)
    }

    #[derive(Default)]
    struct DragState {
        handling_virtual: bool,
        virtual_files: Vec<VirtualFileEntry>,
    }

    /// Decorating `IDropTarget` registered on WebView2's child HWND(s).
    ///
    /// - For Outlook Classic virtual drops (`FileGroupDescriptorW` + `FileContents`,
    ///   without `CF_HDROP`): intercepts the drag, emits frontend overlay events,
    ///   extracts `.msg` (`IStorage`) or attachment (`IStream`/`HGLOBAL`) bytes,
    ///   and stages them in `StagedDropStore`.
    /// - For EVERYTHING else (regular File Explorer `CF_HDROP` files, in-page
    ///   HTML5 drag-and-drop reordering, text/URL drags): forwards 1:1 to
    ///   WebView2's original `IDropTarget` so normal dropzones keep working.
    #[implement(IDropTarget)]
    struct OutlookProxyDropTarget {
        hwnd: HWND,
        inner: IDropTarget,
        app: AppHandle,
        formats: ClipboardFormats,
        state: RefCell<DragState>,
    }

    impl OutlookProxyDropTarget {
        fn new(hwnd: HWND, inner: IDropTarget, app: AppHandle) -> Self {
            Self {
                hwnd,
                inner,
                app,
                formats: ClipboardFormats::register(),
                state: RefCell::new(DragState::default()),
            }
        }

        fn to_client(&self, pt: &POINTL) -> (i32, i32) {
            let mut client = POINT { x: pt.x, y: pt.y };
            let _ = unsafe { ScreenToClient(self.hwnd, &mut client) };
            (client.x, client.y)
        }
    }

    #[allow(non_snake_case)]
    impl IDropTarget_Impl for OutlookProxyDropTarget_Impl {
        fn DragEnter(
            &self,
            pDataObj: Ref<'_, IDataObject>,
            grfKeyState: MODIFIERKEYS_FLAGS,
            pt: &POINTL,
            pdwEffect: *mut DROPEFFECT,
        ) -> WinResult<()> {
            if let Some(data_obj) = pDataObj.as_ref() {
                if !has_cf_hdrop(data_obj) {
                    if let Some(entries) = read_virtual_files(data_obj, &self.formats) {
                        let filenames: Vec<String> =
                            entries.iter().map(|e| e.name.clone()).collect();
                        let (x, y) = self.to_client(pt);

                        {
                            let mut st = self.state.borrow_mut();
                            st.handling_virtual = true;
                            st.virtual_files = entries;
                        }

                        if !pdwEffect.is_null() {
                            unsafe {
                                *pdwEffect = DROPEFFECT_COPY;
                            }
                        }

                        let _ = self.app.emit(
                            EVENT_NATIVE_DRAG_ENTER,
                            NativeDragEnterPayload { filenames, x, y },
                        );
                        return Ok(());
                    }
                }
            }

            {
                let mut st = self.state.borrow_mut();
                st.handling_virtual = false;
                st.virtual_files.clear();
            }

            unsafe { self.inner.DragEnter(pDataObj.as_ref(), grfKeyState, *pt, pdwEffect) }
        }

        fn DragOver(
            &self,
            grfKeyState: MODIFIERKEYS_FLAGS,
            pt: &POINTL,
            pdwEffect: *mut DROPEFFECT,
        ) -> WinResult<()> {
            if self.state.borrow().handling_virtual {
                if !pdwEffect.is_null() {
                    unsafe {
                        *pdwEffect = DROPEFFECT_COPY;
                    }
                }
                return Ok(());
            }

            unsafe { self.inner.DragOver(grfKeyState, *pt, pdwEffect) }
        }

        fn DragLeave(&self) -> WinResult<()> {
            let was_virtual = {
                let mut st = self.state.borrow_mut();
                let prev = st.handling_virtual;
                st.handling_virtual = false;
                st.virtual_files.clear();
                prev
            };

            if was_virtual {
                let _ = self.app.emit(EVENT_NATIVE_DRAG_LEAVE, ());
                return Ok(());
            }

            unsafe { self.inner.DragLeave() }
        }

        fn Drop(
            &self,
            pDataObj: Ref<'_, IDataObject>,
            grfKeyState: MODIFIERKEYS_FLAGS,
            pt: &POINTL,
            pdwEffect: *mut DROPEFFECT,
        ) -> WinResult<()> {
            let (was_virtual, cached_entries) = {
                let mut st = self.state.borrow_mut();
                let prev = st.handling_virtual;
                st.handling_virtual = false;
                let entries = std::mem::take(&mut st.virtual_files);
                (prev, entries)
            };

            if !was_virtual {
                return unsafe { self.inner.Drop(pDataObj.as_ref(), grfKeyState, *pt, pdwEffect) };
            }

            let _ = self.app.emit(EVENT_NATIVE_DRAG_LEAVE, ());

            let Some(data_obj) = pDataObj.as_ref() else {
                if !pdwEffect.is_null() {
                    unsafe {
                        *pdwEffect = DROPEFFECT_NONE;
                    }
                }
                return Ok(());
            };

            // Re-read descriptors on Drop if cache was empty; otherwise reuse indices.
            let entries = if !cached_entries.is_empty() {
                cached_entries
            } else {
                read_virtual_files(data_obj, &self.formats).unwrap_or_default()
            };

            let store = self.app.state::<StagedDropStore>();
            let mut dropped_meta = Vec::new();

            for entry in entries {
                match extract_file_contents(data_obj, self.formats.file_contents, entry.index) {
                    Ok(bytes) => {
                        let size = bytes.len();
                        let id = store.insert(bytes);
                        dropped_meta.push(NativeDroppedFileMeta {
                            id,
                            file_name: entry.name,
                            size,
                        });
                    }
                    Err(err) => {
                        eprintln!(
                            "[outlook-drop] failed extracting virtual file '{}' (idx {}): {err}",
                            entry.name, entry.index
                        );
                    }
                }
            }

            if !dropped_meta.is_empty() {
                let (x, y) = self.to_client(pt);
                let _ = self.app.emit(
                    EVENT_NATIVE_FILE_DROP,
                    NativeFileDropPayload {
                        files: dropped_meta,
                        x,
                        y,
                    },
                );
                if !pdwEffect.is_null() {
                    unsafe {
                        *pdwEffect = DROPEFFECT_COPY;
                    }
                }
            } else if !pdwEffect.is_null() {
                unsafe {
                    *pdwEffect = DROPEFFECT_NONE;
                }
            }

            Ok(())
        }
    }

    fn try_wrap_hwnd(hwnd: HWND, app: &AppHandle, registry: &HookedHwndRegistry) {
        if registry.contains(hwnd) {
            return;
        }

        let prop = unsafe { GetPropW(hwnd, w!("OleDropTargetInterface")) };
        if prop.is_invalid() || prop.0.is_null() {
            return;
        }

        // SAFETY: `ole32!RegisterDragDrop` stores the registered `IDropTarget*`
        // under the "OleDropTargetInterface" window property. Borrowing via
        // `from_raw_borrowed` does not take ownership, and `.clone()` calls
        // `AddRef()` so `original` remains valid after `RevokeDragDrop` releases
        // OLE's reference.
        let Some(original) = (unsafe { IDropTarget::from_raw_borrowed(&prop.0) }).cloned() else {
            return;
        };

        if unsafe { RevokeDragDrop(hwnd) }.is_err() {
            return;
        }

        let proxy: IDropTarget = OutlookProxyDropTarget::new(hwnd, original.clone(), app.clone()).into();
        if let Err(err) = unsafe { RegisterDragDrop(hwnd, &proxy) } {
            eprintln!("[outlook-drop] RegisterDragDrop failed on HWND {:?}: {err}", hwnd);
            // Restore WebView2's original drop target so standard drops remain intact.
            let _ = unsafe { RegisterDragDrop(hwnd, &original) };
            return;
        }

        registry.insert(hwnd);
    }

    /// Scan `window` and all its WebView2 child HWNDs on the main STA thread,
    /// wrapping any registered WebView2 `IDropTarget` with our Outlook-aware
    /// proxy. Safe to call multiple times (idempotent per HWND).
    pub fn attach_to_window(window: &WebviewWindow) {
        let win = window.clone();
        let app = window.app_handle().clone();
        let _ = window.run_on_main_thread(move || {
            let Ok(raw_hwnd) = win.hwnd() else {
                return;
            };
            let root_hwnd = HWND(raw_hwnd.0);
            let registry = app.state::<HookedHwndRegistry>();
            registry.prune_dead();

            try_wrap_hwnd(root_hwnd, &app, &registry);

            let mut children: Vec<HWND> = Vec::new();
            unsafe extern "system" fn enum_proc(hwnd: HWND, lparam: LPARAM) -> BOOL {
                let list = &mut *(lparam.0 as *mut Vec<HWND>);
                list.push(hwnd);
                BOOL(1)
            }
            let _ = unsafe {
                EnumChildWindows(
                    Some(root_hwnd),
                    Some(enum_proc),
                    LPARAM(&mut children as *mut Vec<HWND> as isize),
                )
            };

            for child in children {
                try_wrap_hwnd(child, &app, &registry);
            }
        });
    }
}

#[cfg(target_os = "windows")]
pub use win_impl::{attach_to_window, HookedHwndRegistry};

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn staged_drop_store_inserts_and_takes_once() {
        let store = StagedDropStore::new();
        let id = store.insert(vec![1, 2, 3, 4]);
        assert_eq!(store.take(&id), Some(vec![1, 2, 3, 4]));
        assert_eq!(store.take(&id), None);
    }

    #[test]
    fn staged_drop_store_generates_distinct_ids() {
        let store = StagedDropStore::new();
        let id1 = store.insert(b"first".to_vec());
        let id2 = store.insert(b"second".to_vec());
        assert_ne!(id1, id2);
        assert_eq!(store.take(&id1), Some(b"first".to_vec()));
        assert_eq!(store.take(&id2), Some(b"second".to_vec()));
    }
}
