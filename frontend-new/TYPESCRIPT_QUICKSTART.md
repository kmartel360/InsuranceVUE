# Quick Start: Converting Your First Files to TypeScript

## 1. Install TypeScript Dependencies

```bash
cd frontend-new
npm install
```

This will install:
- `typescript` - TypeScript compiler
- `vue-tsc` - Vue TypeScript checker
- `@types/node` - Node.js type definitions
- `@types/webfontloader` - WebFont Loader types
- `@vue/tsconfig` - Vue TypeScript configuration

## 2. Rename Core Files

These files need to be renamed from `.js` to `.ts`:

```bash
# Entry point
mv src/main.js src/main.ts

# Vite config
mv vite.config.js vite.config.ts

# Theme config (if applicable)
mv themeConfig.js themeConfig.ts
```

## 3. Update index.html

Change the script reference in `index.html`:

```html
<!-- OLD -->
<script type="module" src="/src/main.js"></script>

<!-- NEW -->
<script type="module" src="/src/main.ts"></script>
```

## 4. Example: Convert API Service to TypeScript

**Before (`src/services/api.js`):**
```javascript
import axios from 'axios'
import { API_BASE_URL } from '@/config/api'

const api = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api'
})

api.interceptors.request.use(
  config => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  }
)

export default api
```

**After (`src/services/api.ts`):**
```typescript
import axios, { type AxiosInstance, type InternalAxiosRequestConfig } from 'axios'
import { API_BASE_URL } from '@/config/api'

const api: AxiosInstance = axios.create({
  baseURL: API_BASE_URL ? `${API_BASE_URL}/api` : '/api'
})

api.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    const token = localStorage.getItem('auth_token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    
    const operator = localStorage.getItem('operator') || 'system'
    config.headers['X-Operator'] = operator
    
    if (!(config.data instanceof FormData)) {
      config.headers['Content-Type'] = 'application/json'
    }
    
    return config
  },
  error => Promise.reject(error)
)

export default api
```

## 5. Example: Convert Client API to TypeScript

**Before (`src/services/clientApi.js`):**
```javascript
import api from './api'

export const clientApi = {
  async getClients(params) {
    const response = await api.get('/clients', { params })
    return response.data
  },
  
  async getClient(id) {
    const response = await api.get(`/clients/${id}`)
    return response.data
  },
  
  async createClient(clientData) {
    const response = await api.post('/clients', clientData)
    return response.data
  },
  
  async updateClient(id, clientData) {
    const response = await api.put(`/clients/${id}`, clientData)
    return response.data
  },
  
  async deleteClient(id) {
    await api.delete(`/clients/${id}`)
  }
}
```

**After (`src/services/clientApi.ts`):**
```typescript
import api from './api'
import type { Client, ClientFormData, PaginatedResponse, PaginationParams } from '@/types'

export const clientApi = {
  async getClients(params?: PaginationParams): Promise<PaginatedResponse<Client>> {
    const response = await api.get<PaginatedResponse<Client>>('/clients', { params })
    return response.data
  },
  
  async getClient(id: number): Promise<Client> {
    const response = await api.get<Client>(`/clients/${id}`)
    return response.data
  },
  
  async createClient(clientData: ClientFormData): Promise<Client> {
    const response = await api.post<Client>('/clients', clientData)
    return response.data
  },
  
  async updateClient(id: number, clientData: Partial<ClientFormData>): Promise<Client> {
    const response = await api.put<Client>(`/clients/${id}`, clientData)
    return response.data
  },
  
  async deleteClient(id: number): Promise<void> {
    await api.delete(`/clients/${id}`)
  },
  
  async searchClients(query: string): Promise<Client[]> {
    const response = await api.get<Client[]>('/clients/search', {
      params: { q: query }
    })
    return response.data
  }
}
```

## 6. Example: Convert Vue Component to TypeScript

**Before (DocumentsTab.vue):**
```vue
<script setup>
import { ref, computed, onMounted } from 'vue'
import { documentApi } from '@/services/documentApi'

const props = defineProps({
  policyId: Number,
  clientCustomerCode: String,
  policies: Array
})

const documents = ref([])
const loading = ref(false)
const selectedDocument = ref(null)

const loadDocuments = async () => {
  loading.value = true
  try {
    const data = await documentApi.getDocuments({
      policy_id: props.policyId,
      client_customer_code: props.clientCustomerCode
    })
    documents.value = data
  } catch (error) {
    console.error('Failed to load documents:', error)
  } finally {
    loading.value = false
  }
}

const handleDelete = async (doc) => {
  if (confirm(`Delete ${doc.filename}?`)) {
    await documentApi.deleteDocument(doc.id)
    await loadDocuments()
  }
}

onMounted(() => {
  loadDocuments()
})
</script>
```

**After (DocumentsTab.vue):**
```vue
<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import type { Ref } from 'vue'
import { documentApi } from '@/services/documentApi'
import type { Document, Policy } from '@/types'

interface Props {
  policyId?: number
  clientCustomerCode?: string
  policies?: Policy[]
}

const props = withDefaults(defineProps<Props>(), {
  policies: () => []
})

const documents: Ref<Document[]> = ref([])
const loading = ref(false)
const selectedDocument: Ref<Document | null> = ref(null)

const loadDocuments = async (): Promise<void> => {
  loading.value = true
  try {
    const data = await documentApi.getDocuments({
      policy_id: props.policyId,
      client_customer_code: props.clientCustomerCode
    })
    documents.value = data
  } catch (error) {
    console.error('Failed to load documents:', error)
  } finally {
    loading.value = false
  }
}

const handleDelete = async (doc: Document): Promise<void> => {
  if (confirm(`Delete ${doc.filename}?`)) {
    await documentApi.deleteDocument(doc.id)
    await loadDocuments()
  }
}

onMounted(() => {
  loadDocuments()
})
</script>
```

## 7. Example: Convert Pinia Store to TypeScript

**Before (src/stores/client.js):**
```javascript
import { defineStore } from 'pinia'
import { clientApi } from '@/services/clientApi'

export const useClientStore = defineStore('client', {
  state: () => ({
    clients: [],
    currentClient: null,
    loading: false,
    error: null
  }),
  
  actions: {
    async fetchClients() {
      this.loading = true
      try {
        const data = await clientApi.getClients()
        this.clients = data.data
      } catch (e) {
        this.error = e.message
      } finally {
        this.loading = false
      }
    },
    
    async fetchClient(id) {
      this.loading = true
      try {
        this.currentClient = await clientApi.getClient(id)
      } catch (e) {
        this.error = e.message
      } finally {
        this.loading = false
      }
    }
  }
})
```

**After (src/stores/client.ts):**
```typescript
import { defineStore } from 'pinia'
import { clientApi } from '@/services/clientApi'
import type { Client } from '@/types'

interface ClientState {
  clients: Client[]
  currentClient: Client | null
  loading: boolean
  error: string | null
}

export const useClientStore = defineStore('client', {
  state: (): ClientState => ({
    clients: [],
    currentClient: null,
    loading: false,
    error: null
  }),
  
  getters: {
    getClientById: (state) => (id: number): Client | undefined => {
      return state.clients.find(c => c.id === id)
    },
    
    activeClients: (state): Client[] => {
      return state.clients.filter(c => c.created_at)  // Example filter
    }
  },
  
  actions: {
    async fetchClients(): Promise<void> {
      this.loading = true
      this.error = null
      try {
        const data = await clientApi.getClients()
        this.clients = data.data
      } catch (e) {
        this.error = e instanceof Error ? e.message : 'Failed to fetch clients'
        throw e
      } finally {
        this.loading = false
      }
    },
    
    async fetchClient(id: number): Promise<void> {
      this.loading = true
      this.error = null
      try {
        this.currentClient = await clientApi.getClient(id)
      } catch (e) {
        this.error = e instanceof Error ? e.message : 'Failed to fetch client'
        throw e
      } finally {
        this.loading = false
      }
    },
    
    async createClient(clientData: Partial<Client>): Promise<Client> {
      this.loading = true
      this.error = null
      try {
        const newClient = await clientApi.createClient(clientData)
        this.clients.push(newClient)
        return newClient
      } catch (e) {
        this.error = e instanceof Error ? e.message : 'Failed to create client'
        throw e
      } finally {
        this.loading = false
      }
    }
  }
})
```

## 8. Running Type Checks

Once you've converted some files, run type checking:

```bash
# Type check only (no build)
npm run type-check

# Type check + build
npm run build

# Development (with type checking in background)
npm run dev
```

## 9. Common Type Issues & Fixes

### Issue: "Cannot find module '@/types'"
**Fix:** Make sure you created `src/types/index.ts` and it's exporting types

### Issue: "Property 'x' does not exist on type 'never'"
**Fix:** Add proper type annotation to your ref/variable:
```typescript
// Bad
const data = ref([])

// Good
const data = ref<Client[]>([])
```

### Issue: "Type 'null' is not assignable to type 'X'"
**Fix:** Use union type:
```typescript
const client: Client | null = null
```

### Issue: "Argument of type 'string' is not assignable to parameter of type 'number'"
**Fix:** Convert the type:
```typescript
const id = Number(route.params.id)
// or
const id = parseInt(route.params.id as string)
```

## 10. Gradual Migration Tips

1. **Start with types** - Create type definitions first
2. **Convert utilities** - Small, isolated functions first
3. **Convert services** - API services benefit most from types
4. **Convert stores** - Type-safe state management
5. **Convert components** - Do most-used components first
6. **Use `any` temporarily** - Don't get blocked, refine later
7. **Test frequently** - Run `npm run type-check` often

## Benefits You'll See Immediately

✅ **Auto-completion** - IDE suggests properties and methods
✅ **Type errors at compile-time** - Catch bugs before runtime
✅ **Refactoring confidence** - Safe renames and restructuring
✅ **Self-documenting code** - Types serve as inline documentation
✅ **Better API integration** - Type-safe request/response handling

## Next Steps

1. Run `npm install` to install TypeScript dependencies
2. Rename `src/main.js` to `src/main.ts`
3. Update `index.html` script reference
4. Start converting service files
5. Convert stores
6. Gradually convert components

Your application will continue working throughout the migration! TypeScript and JavaScript files can coexist.
