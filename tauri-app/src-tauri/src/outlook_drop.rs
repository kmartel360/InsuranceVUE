use std::collections::HashMap;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

use tauri::ipc::Response;
use tauri::State;

/// Maximum age for an unclaimed in-memory staged drop before automatic eviction.
const STAGED_DROP_TTL: Duration = Duration::from_secs(300);

/// Maximum size for a single dropped file (50 MiB).
#[cfg(target_os = "windows")]
const MAX_DROPPED_FILE_BYTES: usize = 50 * 1024 * 1024;

/// Maximum number of files extracted in a single drop operation.
#[cfg(target_os = "windows")]
const MAX_FILES_PER_DROP: usize = 20;

struct StagedDropEntry {
    bytes: Vec<u8>,
    created_at: Instant,
}

/// Thread-safe, short-lived in-memory buffer for files extracted from native
/// Windows OLE drops (both Classic Outlook virtual `.msg`/attachment items and
/// regular Windows Explorer `CF_HDROP` files). Passing only lightweight metadata
/// over Tauri events and letting the frontend claim raw bytes via
/// `take_dropped_file` keeps `IDropTarget::Drop` instant and avoids writing
/// client PII to disk.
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
    use std::ffi::{c_void, OsString};
    use std::os::windows::ffi::OsStringExt;
    use std::path::PathBuf;
    use std::ptr;
    use std::sync::Mutex;

    use serde::Serialize;
    use tauri::{AppHandle, Emitter, Manager, WebviewWindow};
    use webview2_com::Microsoft::Web::WebView2::Win32::ICoreWebView2Controller4;
    use windows::core::{implement, w, Interface, Ref, Result as WinResult};
    use windows::Win32::Foundation::{
        DRAGDROP_E_INVALIDHWND, HGLOBAL, HWND, LPARAM, POINT, POINTL,
    };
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
    use windows::Win32::System::Threading::GetCurrentProcessId;
    use windows::Win32::UI::Shell::{
        DragQueryFileW, FD_ATTRIBUTES, FILEDESCRIPTORA, FILEDESCRIPTORW, FILEGROUPDESCRIPTORA,
        FILEGROUPDESCRIPTORW, HDROP,
    };
    use windows::Win32::UI::WindowsAndMessaging::{
        EnumChildWindows, GetWindowThreadProcessId, IsWindow,
    };
    use windows_core::BOOL;

    use super::{StagedDropStore, MAX_DROPPED_FILE_BYTES, MAX_FILES_PER_DROP};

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

    /// Tracks in-process HWNDs that already have our `IDropTarget` registered
    /// so repeated `attach_to_window` calls (e.g. on page loads) are idempotent.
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

    #[derive(Clone, Debug)]
    enum PendingDropKind {
        None,
        DiskFiles(Vec<PathBuf>),
        VirtualFiles(Vec<VirtualFileEntry>),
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

    fn read_disk_files(data_obj: &IDataObject) -> Option<Vec<PathBuf>> {
        let fmt = FORMATETC {
            cfFormat: CF_HDROP.0,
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

        let hdrop = HDROP(unsafe { guard.0.u.hGlobal.0 });
        if hdrop.0.is_null() {
            return None;
        }

        let count = unsafe { DragQueryFileW(hdrop, 0xFFFF_FFFF, None) } as usize;
        if count == 0 {
            return None;
        }

        let mut paths = Vec::with_capacity(count.min(MAX_FILES_PER_DROP));
        for i in 0..count.min(MAX_FILES_PER_DROP) {
            let char_count = unsafe { DragQueryFileW(hdrop, i as u32, None) } as usize;
            if char_count == 0 {
                continue;
            }
            let mut buf = vec![0u16; char_count + 1];
            let written = unsafe { DragQueryFileW(hdrop, i as u32, Some(&mut buf)) } as usize;
            if written > 0 {
                let path = PathBuf::from(OsString::from_wide(&buf[..written]));
                if path.is_file() {
                    paths.push(path);
                }
            }
        }

        if paths.is_empty() {
            None
        } else {
            Some(paths)
        }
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
            let count = unsafe { ptr::read_unaligned(ptr::addr_of!((*fgd).cItems)) } as usize;
            if count == 0 {
                return None;
            }

            let header_size = std::mem::offset_of!(FILEGROUPDESCRIPTORW, fgd);
            let descriptor_size = std::mem::size_of::<FILEDESCRIPTORW>();
            let max_fit = total_size.saturating_sub(header_size) / descriptor_size;
            let safe_count = count.min(max_fit).min(MAX_FILES_PER_DROP);

            let descriptors_ptr =
                unsafe { std::ptr::addr_of!((*fgd).fgd) as *const FILEDESCRIPTORW };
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
            let count = unsafe { ptr::read_unaligned(ptr::addr_of!((*fgd).cItems)) } as usize;
            if count == 0 {
                return None;
            }

            let header_size = std::mem::offset_of!(FILEGROUPDESCRIPTORA, fgd);
            let descriptor_size = std::mem::size_of::<FILEDESCRIPTORA>();
            let max_fit = total_size.saturating_sub(header_size) / descriptor_size;
            let safe_count = count.min(max_fit).min(MAX_FILES_PER_DROP);

            let descriptors_ptr =
                unsafe { std::ptr::addr_of!((*fgd).fgd) as *const FILEDESCRIPTORA };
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
        let _ = unsafe { stream.Seek(0, STREAM_SEEK_SET, None) };

        let mut out = Vec::new();
        let mut buf = vec![0u8; 64 * 1024];
        loop {
            let mut read = 0u32;
            let hr = unsafe {
                stream.Read(
                    buf.as_mut_ptr() as *mut c_void,
                    buf.len() as u32,
                    Some(&mut read),
                )
            };
            if hr.is_err() {
                return Err(format!("IStream::Read failed: {hr:?}"));
            }
            if read == 0 {
                break;
            }
            let n = read as usize;
            if out.len().saturating_add(n) > MAX_DROPPED_FILE_BYTES {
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

            // Release dest_storage so compound-file headers/sectors flush into lock_bytes.
            drop(dest_storage);

            let mut stat = STATSTG::default();
            lock_bytes
                .Stat(&mut stat, STATFLAG_NONAME.0 as u32)
                .map_err(|e| format!("ILockBytes::Stat failed: {e}"))?;
            let exact_size = stat.cbSize as usize;
            if exact_size == 0 {
                return Err("Extracted Outlook storage was empty.".to_string());
            }
            if exact_size > MAX_DROPPED_FILE_BYTES {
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
            if size > MAX_DROPPED_FILE_BYTES {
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

    fn read_disk_file_capped(path: &PathBuf) -> Result<(String, Vec<u8>), String> {
        let meta = std::fs::metadata(path)
            .map_err(|e| format!("Could not read metadata for {}: {e}", path.display()))?;
        if meta.len() as usize > MAX_DROPPED_FILE_BYTES {
            return Err(format!("{} exceeds 50 MB size limit.", path.display()));
        }
        let file_name = path
            .file_name()
            .map(|n| n.to_string_lossy().to_string())
            .filter(|s| !s.is_empty())
            .unwrap_or_else(|| "file".to_string());
        let bytes =
            std::fs::read(path).map_err(|e| format!("Could not read {}: {e}", path.display()))?;
        Ok((file_name, bytes))
    }

    /// Native Windows `IDropTarget` registered on the in-process WebView2
    /// container HWND(s) (with `ICoreWebView2Controller4::SetAllowExternalDrop(false)`
    /// so in-page HTML5 drag-and-drop continues working natively).
    ///
    /// Accepts both:
    /// - Standard Windows File Explorer drops (`CF_HDROP`)
    /// - Classic Outlook virtual drops (`FileGroupDescriptorW` + `FileContents`
    ///   backed by `TYMED_ISTORAGE` for `.msg` emails or `TYMED_ISTREAM`/`HGLOBAL`
    ///   for attachments).
    #[implement(IDropTarget)]
    struct NativeFileDropTarget {
        hwnd: HWND,
        app: AppHandle,
        formats: ClipboardFormats,
        pending: RefCell<PendingDropKind>,
    }

    impl NativeFileDropTarget {
        fn new(hwnd: HWND, app: AppHandle) -> Self {
            Self {
                hwnd,
                app,
                formats: ClipboardFormats::register(),
                pending: RefCell::new(PendingDropKind::None),
            }
        }

        fn to_client(&self, pt: &POINTL) -> (i32, i32) {
            let mut client = POINT { x: pt.x, y: pt.y };
            let _ = unsafe { ScreenToClient(self.hwnd, &mut client) };
            (client.x, client.y)
        }

        fn inspect_data_object(&self, data_obj: &IDataObject) -> (PendingDropKind, Vec<String>) {
            if let Some(paths) = read_disk_files(data_obj) {
                let names = paths
                    .iter()
                    .filter_map(|p| p.file_name().map(|n| n.to_string_lossy().to_string()))
                    .collect();
                return (PendingDropKind::DiskFiles(paths), names);
            }
            if let Some(entries) = read_virtual_files(data_obj, &self.formats) {
                let names = entries.iter().map(|e| e.name.clone()).collect();
                return (PendingDropKind::VirtualFiles(entries), names);
            }
            (PendingDropKind::None, Vec::new())
        }
    }

    #[allow(non_snake_case)]
    impl IDropTarget_Impl for NativeFileDropTarget_Impl {
        fn DragEnter(
            &self,
            pDataObj: Ref<'_, IDataObject>,
            _grfKeyState: MODIFIERKEYS_FLAGS,
            pt: &POINTL,
            pdwEffect: *mut DROPEFFECT,
        ) -> WinResult<()> {
            let (kind, filenames) = match pDataObj.as_ref() {
                Some(data_obj) => self.inspect_data_object(data_obj),
                None => (PendingDropKind::None, Vec::new()),
            };

            let accepted = !matches!(kind, PendingDropKind::None);
            *self.pending.borrow_mut() = kind;

            if !pdwEffect.is_null() {
                unsafe {
                    *pdwEffect = if accepted {
                        DROPEFFECT_COPY
                    } else {
                        DROPEFFECT_NONE
                    };
                }
            }

            if accepted {
                let (x, y) = self.to_client(pt);
                let _ = self.app.emit(
                    EVENT_NATIVE_DRAG_ENTER,
                    NativeDragEnterPayload { filenames, x, y },
                );
            }

            Ok(())
        }

        fn DragOver(
            &self,
            _grfKeyState: MODIFIERKEYS_FLAGS,
            _pt: &POINTL,
            pdwEffect: *mut DROPEFFECT,
        ) -> WinResult<()> {
            let accepted = !matches!(*self.pending.borrow(), PendingDropKind::None);
            if !pdwEffect.is_null() {
                unsafe {
                    *pdwEffect = if accepted {
                        DROPEFFECT_COPY
                    } else {
                        DROPEFFECT_NONE
                    };
                }
            }
            Ok(())
        }

        fn DragLeave(&self) -> WinResult<()> {
            let was_active = !matches!(
                std::mem::replace(&mut *self.pending.borrow_mut(), PendingDropKind::None),
                PendingDropKind::None
            );
            if was_active {
                let _ = self.app.emit(EVENT_NATIVE_DRAG_LEAVE, ());
            }
            Ok(())
        }

        fn Drop(
            &self,
            pDataObj: Ref<'_, IDataObject>,
            _grfKeyState: MODIFIERKEYS_FLAGS,
            pt: &POINTL,
            pdwEffect: *mut DROPEFFECT,
        ) -> WinResult<()> {
            let pending = std::mem::replace(&mut *self.pending.borrow_mut(), PendingDropKind::None);
            let _ = self.app.emit(EVENT_NATIVE_DRAG_LEAVE, ());

            let Some(data_obj) = pDataObj.as_ref() else {
                if !pdwEffect.is_null() {
                    unsafe {
                        *pdwEffect = DROPEFFECT_NONE;
                    }
                }
                return Ok(());
            };

            let kind = if matches!(pending, PendingDropKind::None) {
                self.inspect_data_object(data_obj).0
            } else {
                pending
            };

            let store = self.app.state::<StagedDropStore>();
            let mut dropped_meta = Vec::new();

            match kind {
                PendingDropKind::DiskFiles(paths) => {
                    for path in paths {
                        match read_disk_file_capped(&path) {
                            Ok((file_name, bytes)) => {
                                let size = bytes.len();
                                let id = store.insert(bytes);
                                dropped_meta.push(NativeDroppedFileMeta {
                                    id,
                                    file_name,
                                    size,
                                });
                            }
                            Err(err) => {
                                eprintln!("[outlook-drop] failed reading dropped file: {err}");
                            }
                        }
                    }
                }
                PendingDropKind::VirtualFiles(entries) => {
                    for entry in entries {
                        match extract_file_contents(
                            data_obj,
                            self.formats.file_contents,
                            entry.index,
                        ) {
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
                }
                PendingDropKind::None => {}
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

    fn is_in_current_process(hwnd: HWND, current_pid: u32) -> bool {
        let mut pid = 0u32;
        let tid = unsafe { GetWindowThreadProcessId(hwnd, Some(&mut pid)) };
        tid != 0 && pid == current_pid
    }

    fn try_register_on_hwnd(
        hwnd: HWND,
        current_pid: u32,
        app: &AppHandle,
        registry: &HookedHwndRegistry,
    ) {
        if !is_in_current_process(hwnd, current_pid) || registry.contains(hwnd) {
            return;
        }

        let target: IDropTarget = NativeFileDropTarget::new(hwnd, app.clone()).into();
        let revoke_res = unsafe { RevokeDragDrop(hwnd) };
        if revoke_res == Err(DRAGDROP_E_INVALIDHWND.into()) {
            return;
        }

        if unsafe { RegisterDragDrop(hwnd, &target) }.is_ok() {
            registry.insert(hwnd);
        }
    }

    /// Disable WebView2's external OS drop handler (keeping in-page HTML5
    /// drag-and-drop enabled) and register our native `IDropTarget` on the
    /// in-process container child HWNDs — identical to `wry`'s own safe
    /// registration pattern, but handling both `CF_HDROP` and Classic Outlook
    /// `CFSTR_FILEDESCRIPTORW` / `CFSTR_FILECONTENTS`.
    pub fn attach_to_window(window: &WebviewWindow) {
        let win = window.clone();
        let app = window.app_handle().clone();

        let _ = window.with_webview(move |platform_webview| {
            // Disable external drops in WebView2 so OLE routes them to our
            // in-process IDropTarget; in-page HTML5 drag-and-drop stays enabled.
            unsafe {
                if let Ok(c4) = platform_webview.controller().cast::<ICoreWebView2Controller4>() {
                    let _ = c4.SetAllowExternalDrop(false);
                }
            }

            let Ok(raw_hwnd) = win.hwnd() else {
                return;
            };
            let root_hwnd = HWND(raw_hwnd.0);
            let current_pid = unsafe { GetCurrentProcessId() };
            let registry = app.state::<HookedHwndRegistry>();
            registry.prune_dead();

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
                try_register_on_hwnd(child, current_pid, &app, &registry);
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
