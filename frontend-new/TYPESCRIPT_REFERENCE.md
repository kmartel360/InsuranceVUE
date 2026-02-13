# TypeScript Strict Mode - Quick Reference

## 🚫 Forbidden Patterns (Will Cause Errors)

### ❌ Using `any`
```typescript
// BAD
const data: any = response.data
const items: any[] = []

// GOOD
const data: Client = response.data
const items: Client[] = []
```

### ❌ Implicit `any`
```typescript
// BAD - parameter has implicit any
function processUser(user) {
  return user.name
}

// GOOD
function processUser(user: User): string {
  return user.name
}
```

### ❌ Untyped refs
```typescript
// BAD - ref has type never[]
const items = ref([])

// GOOD
const items = ref<Client[]>([])
const item = ref<Client | null>(null)
```

### ❌ Nullable without union
```typescript
// BAD - strict null checks will error
const client: Client = null

// GOOD
const client: Client | null = null
const client: Client | undefined = undefined
```

---

## ✅ Required Patterns

### Function Types
```typescript
// All parameters and return types must be explicit
function getClient(id: number): Promise<Client> {
  return clientApi.getClient(id)
}

// Arrow functions
const deleteClient = async (id: number): Promise<void> => {
  await clientApi.deleteClient(id)
}

// No return value
function logMessage(message: string): void {
  console.log(message)
}
```

### Ref Types
```typescript
import type { Ref } from 'vue'

// Simple types
const count: Ref<number> = ref(0)
const name: Ref<string> = ref('')
const isActive: Ref<boolean> = ref(false)

// Object types
const client: Ref<Client | null> = ref(null)
const clients: Ref<Client[]> = ref([])

// Complex types
const formData: Ref<Partial<Client>> = ref({})
const selected: Ref<Set<number>> = ref(new Set())
```

### Computed Types
```typescript
import type { ComputedRef } from 'vue'

const fullName: ComputedRef<string> = computed(() => {
  return `${client.value.first_name} ${client.value.last_name}`
})

const isValid: ComputedRef<boolean> = computed(() => {
  return formData.value.first_name !== undefined
})
```

### Vue Component Props
```typescript
interface Props {
  // Required prop
  client: Client
  
  // Optional props
  editable?: boolean
  maxHeight?: number
  
  // With default (use withDefaults)
  size?: 'small' | 'medium' | 'large'
}

const props = withDefaults(defineProps<Props>(), {
  editable: false,
  maxHeight: 600,
  size: 'medium'
})
```

### Vue Component Emits
```typescript
interface Emits {
  // No payload
  (e: 'close'): void
  (e: 'cancel'): void
  
  // With payload
  (e: 'update', client: Client): void
  (e: 'delete', id: number): void
  (e: 'select', clients: Client[]): void
}

const emit = defineEmits<Emits>()

// Usage
emit('close')
emit('update', updatedClient)
emit('delete', clientId)
```

### Handling Unknown Data
```typescript
// Use unknown, then narrow
function processResponse(data: unknown): Client {
  // Type guard
  if (isClient(data)) {
    return data
  }
  throw new Error('Invalid client data')
}

// Type guard function
function isClient(obj: unknown): obj is Client {
  return (
    typeof obj === 'object' &&
    obj !== null &&
    'id' in obj &&
    'customer_code' in obj &&
    'first_name' in obj
  )
}
```

### Array Types
```typescript
// Typed arrays
const ids: number[] = [1, 2, 3]
const names: string[] = ['John', 'Jane']
const clients: Client[] = []

// Array of unions
const statuses: ('active' | 'pending')[] = ['active', 'pending']

// Array access with strict index checking
const firstClient: Client | undefined = clients[0]  // Can be undefined!
if (firstClient) {
  console.log(firstClient.name)
}
```

### Object Types
```typescript
// Record for dynamic keys
const clientMap: Record<number, Client> = {}
clientMap[1] = client

// Partial for optional fields
const updates: Partial<Client> = {
  email: 'new@email.com'
}

// Pick for subset
type ClientName = Pick<Client, 'first_name' | 'last_name'>

// Omit for exclusion
type ClientInput = Omit<Client, 'id' | 'created_at' | 'updated_at'>
```

### Async Functions
```typescript
// Always explicitly type Promise return
async function fetchClients(): Promise<Client[]> {
  const response = await api.get<Client[]>('/clients')
  return response.data
}

// Void for no return
async function deleteClient(id: number): Promise<void> {
  await api.delete(`/clients/${id}`)
}

// Error handling
async function safeDelete(id: number): Promise<boolean> {
  try {
    await api.delete(`/clients/${id}`)
    return true
  } catch (error) {
    // Type narrow the error
    if (error instanceof Error) {
      console.error(error.message)
    }
    return false
  }
}
```

### Union Types
```typescript
// Status unions
type Status = 'active' | 'pending' | 'cancelled'
const status: Status = 'active'

// Type unions
type ID = number | string
const id: ID = 123

// Nullable unions
type MaybeClient = Client | null
type OptionalClient = Client | undefined
type NullableClient = Client | null | undefined
```

### Event Handlers
```typescript
// DOM events
const handleClick = (event: MouseEvent): void => {
  console.log(event.clientX, event.clientY)
}

const handleInput = (event: Event): void => {
  const target = event.target as HTMLInputElement
  console.log(target.value)
}

// Custom events
const handleUpdate = (client: Client): void => {
  emit('update', client)
}
```

### Form Data
```typescript
// Form state
interface FormData {
  firstName: string
  lastName: string
  email: string
  phone?: string
}

const formData: Ref<FormData> = ref({
  firstName: '',
  lastName: '',
  email: '',
  phone: undefined
})

// Form submission
const handleSubmit = async (): Promise<void> => {
  if (!isValidForm(formData.value)) {
    return
  }
  
  await submitForm(formData.value)
}

function isValidForm(data: FormData): boolean {
  return data.firstName.length > 0 && data.lastName.length > 0
}
```

### API Calls with Axios
```typescript
import type { AxiosResponse } from 'axios'

// Typed response
const response: AxiosResponse<Client> = await api.get<Client>(`/clients/${id}`)
const client: Client = response.data

// Typed request
const newClient: ClientFormData = { first_name: 'John', last_name: 'Doe' }
const response2 = await api.post<Client>('/clients', newClient)

// Error handling
try {
  const data = await api.get<Client[]>('/clients')
  return data.data
} catch (error) {
  if (axios.isAxiosError(error)) {
    console.error(error.response?.data)
  }
  throw error
}
```

### Pinia Store
```typescript
import { defineStore } from 'pinia'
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
    clientCount: (state): number => state.clients.length,
    
    getById: (state) => (id: number): Client | undefined => {
      return state.clients.find(c => c.id === id)
    }
  },
  
  actions: {
    async fetchClients(): Promise<void> {
      this.loading = true
      this.error = null
      try {
        const data = await clientApi.getClients()
        this.clients = data.data
      } catch (error) {
        this.error = error instanceof Error ? error.message : 'Unknown error'
        throw error
      } finally {
        this.loading = false
      }
    }
  }
})
```

### Composables
```typescript
import { ref, computed } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import type { Client } from '@/types'

interface UseClientsOptions {
  autoLoad?: boolean
  pageSize?: number
}

interface UseClientsReturn {
  clients: Ref<Client[]>
  loading: Ref<boolean>
  error: Ref<string | null>
  totalCount: ComputedRef<number>
  fetchClients: () => Promise<void>
  createClient: (data: Partial<Client>) => Promise<Client>
  updateClient: (id: number, data: Partial<Client>) => Promise<Client>
  deleteClient: (id: number) => Promise<void>
}

export function useClients(options: UseClientsOptions = {}): UseClientsReturn {
  const clients = ref<Client[]>([])
  const loading = ref<boolean>(false)
  const error = ref<string | null>(null)
  
  const totalCount = computed<number>(() => clients.value.length)
  
  const fetchClients = async (): Promise<void> => {
    loading.value = true
    error.value = null
    try {
      const response = await clientApi.getClients()
      clients.value = response.data
    } catch (e) {
      error.value = e instanceof Error ? e.message : 'Failed to fetch'
      throw e
    } finally {
      loading.value = false
    }
  }
  
  const createClient = async (data: Partial<Client>): Promise<Client> => {
    const newClient = await clientApi.createClient(data)
    clients.value.push(newClient)
    return newClient
  }
  
  const updateClient = async (id: number, data: Partial<Client>): Promise<Client> => {
    const updated = await clientApi.updateClient(id, data)
    const index = clients.value.findIndex(c => c.id === id)
    if (index !== -1) {
      clients.value[index] = updated
    }
    return updated
  }
  
  const deleteClient = async (id: number): Promise<void> => {
    await clientApi.deleteClient(id)
    clients.value = clients.value.filter(c => c.id !== id)
  }
  
  if (options.autoLoad) {
    fetchClients()
  }
  
  return {
    clients,
    loading,
    error,
    totalCount,
    fetchClients,
    createClient,
    updateClient,
    deleteClient
  }
}
```

---

## 🔍 Type Narrowing Patterns

### Using `typeof`
```typescript
function process(value: string | number): string {
  if (typeof value === 'string') {
    return value.toUpperCase()  // value is string here
  } else {
    return value.toString()  // value is number here
  }
}
```

### Using `instanceof`
```typescript
function handleError(error: unknown): string {
  if (error instanceof Error) {
    return error.message
  } else if (error instanceof AxiosError) {
    return error.response?.data?.message || 'API error'
  } else {
    return 'Unknown error'
  }
}
```

### Using `in` operator
```typescript
function processResponse(response: SuccessResponse | ErrorResponse): void {
  if ('error' in response) {
    console.error(response.error)  // ErrorResponse
  } else {
    console.log(response.data)  // SuccessResponse
  }
}
```

### Type Guards
```typescript
function isClient(obj: unknown): obj is Client {
  return (
    typeof obj === 'object' &&
    obj !== null &&
    'id' in obj &&
    typeof obj.id === 'number'
  )
}

// Usage
const data: unknown = response.data
if (isClient(data)) {
  console.log(data.customer_code)  // data is Client here
}
```

### Discriminated Unions
```typescript
type Result<T> = 
  | { success: true, data: T }
  | { success: false, error: string }

function handleResult<T>(result: Result<T>): T | null {
  if (result.success) {
    return result.data  // TypeScript knows data exists
  } else {
    console.error(result.error)  // TypeScript knows error exists
    return null
  }
}
```

---

## 🎯 Common Scenarios

### Handling Null/Undefined
```typescript
// Optional chaining
const email = client?.email ?? 'No email'

// Nullish coalescing
const name = client.name ?? 'Unknown'

// Non-null assertion (use sparingly!)
const definitelyExists = maybeClient!.name

// Type guard
if (client) {
  console.log(client.name)  // client is not null here
}
```

### Array Operations
```typescript
const clients: Client[] = []

// Find (returns undefined if not found)
const client: Client | undefined = clients.find(c => c.id === 1)

// Filter (always returns array)
const active: Client[] = clients.filter(c => c.status === 'active')

// Map
const names: string[] = clients.map(c => c.first_name)

// Reduce
const totalPremium: number = policies.reduce((sum, p) => sum + p.premium, 0)
```

### Object Iteration
```typescript
const obj: Record<string, string> = { foo: 'bar' }

// Keys
Object.keys(obj).forEach((key: string) => {
  const value: string = obj[key]!  // Use ! or check
  console.log(key, value)
})

// Entries
Object.entries(obj).forEach(([key, value]: [string, string]) => {
  console.log(key, value)
})
```

### Type Assertions (Last Resort)
```typescript
// Use only when you know better than TypeScript
const input = event.target as HTMLInputElement
const data = response as Client

// Prefer type guards instead
function isHTMLInputElement(el: EventTarget | null): el is HTMLInputElement {
  return el !== null && 'value' in el
}

if (isHTMLInputElement(event.target)) {
  console.log(event.target.value)
}
```

---

## 📋 Quick Checklist

Before committing any TypeScript file:

- [ ] No `any` types used
- [ ] All function parameters are typed
- [ ] All function return types are explicit
- [ ] All refs have explicit types: `ref<Type>(value)`
- [ ] Props use `defineProps<Interface>()`
- [ ] Emits use `defineEmits<Interface>()`
- [ ] Nullable types use explicit unions: `Type | null`
- [ ] Array access handles possible `undefined`
- [ ] Unknown data is narrowed with type guards
- [ ] No `@ts-ignore` without excellent justification
- [ ] Run `npm run type-check` - no errors

---

## 🆘 When You're Stuck

### "I don't know the type"
1. Check `src/types/index.ts`
2. Import the type: `import type { Client } from '@/types'`
3. Use IDE hover to see inferred types
4. If truly unknown, use `unknown` and narrow it

### "Type error I don't understand"
1. Read the error message carefully - it usually tells you what's wrong
2. Check if you're missing `| null` or `| undefined`
3. Check if array access needs `[0]` → use optional chaining `?.[0]`
4. Hover over variables to see what TypeScript thinks the type is

### "Cannot assign to readonly property"
1. Object is readonly - create a new object
2. Use spread: `{ ...obj, newProp: value }`
3. Or copy: `Object.assign({}, obj, { newProp: value })`

### "Property doesn't exist on type"
1. Check if property is optional: `obj.prop?.subProp`
2. Check if type definition is complete
3. Type narrow first if dealing with unions

---

**Remember:** Strict TypeScript is your friend! It catches bugs at compile-time instead of runtime. The extra typing is worth it for the safety and IDE support you get.
