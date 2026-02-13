# TypeScript Migration Plan

## Overview
Gradual migration from JavaScript to TypeScript for the Insurance Client Management frontend.

## Benefits of TypeScript
- **Type Safety**: Catch errors at compile-time instead of runtime
- **Better IDE Support**: IntelliSense, auto-completion, and refactoring tools
- **Self-Documenting Code**: Types serve as inline documentation
- **Enhanced Maintainability**: Easier to understand and refactor large codebases
- **API Integration**: Type-safe API calls with proper request/response types

## Migration Strategy: Gradual Adoption

TypeScript supports mixing .js and .ts files, so we can convert incrementally:

### Phase 1: Setup (1 hour)
✅ Install TypeScript dependencies
✅ Create tsconfig.json
✅ Rename config files to .ts
✅ Update build scripts

### Phase 2: Type Definitions (2-3 hours)
- Define core types (Client, Policy, Document, etc.)
- Create API types (request/response interfaces)
- Define store types
- Create utility types

### Phase 3: Services & Utils (3-4 hours)
- Convert API services to TypeScript
- Convert utility functions
- Add type annotations to existing code

### Phase 4: Stores (2-3 hours)
- Convert Pinia stores to TypeScript
- Add typed state, getters, actions

### Phase 5: Components (ongoing)
- Convert components gradually (most used first)
- Add `lang="ts"` to script tags
- Type props, emits, and composables

### Phase 6: Strict Mode (optional)
- Enable strict TypeScript checks
- Fix remaining type issues
- Remove any remaining `any` types

## Installation

```bash
cd frontend-new

# Install TypeScript and related dependencies
npm install --save-dev typescript @types/node @vue/tsconfig vue-tsc

# Optional: Install type definitions for third-party libraries
npm install --save-dev @types/webfontloader
```

## Configuration Files

### tsconfig.json (New)
Replaces jsconfig.json with TypeScript-specific settings

### vite.config.ts (Rename from .js)
Update Vite configuration to TypeScript

### main.ts (Rename from .js)
Entry point in TypeScript

## File Naming Conventions

- **JavaScript**: `.js` → **TypeScript**: `.ts`
- **Vue Components**: Keep `.vue` extension, add `lang="ts"` to script tag
- **Type Definitions**: Create `.d.ts` files in `src/types/`

## Example Conversions

### Before (JavaScript)
```javascript
// src/services/api.js
export const getClient = async (id) => {
  const response = await api.get(`/clients/${id}`)
  return response.data
}
```

### After (TypeScript)
```typescript
// src/services/api.ts
import type { Client } from '@/types'

export const getClient = async (id: number): Promise<Client> => {
  const response = await api.get<Client>(`/clients/${id}`)
  return response.data
}
```

### Before (Vue Component)
```vue
<script setup>
import { ref } from 'vue'

const props = defineProps({
  client: Object,
  editable: Boolean
})

const emit = defineEmits(['update', 'delete'])
</script>
```

### After (Vue Component with TypeScript)
```vue
<script setup lang="ts">
import { ref } from 'vue'
import type { Client } from '@/types'

interface Props {
  client: Client
  editable?: boolean
}

interface Emits {
  (e: 'update', client: Client): void
  (e: 'delete', id: number): void
}

const props = withDefaults(defineProps<Props>(), {
  editable: false
})

const emit = defineEmits<Emits>()
</script>
```

## Type Definitions Structure

```
src/types/
├── index.ts           # Main export file
├── models.ts          # Database models (Client, Policy, Document, etc.)
├── api.ts             # API request/response types
├── components.ts      # Component-specific types
├── stores.ts          # Store state types
└── utils.ts           # Utility types
```

## Common Patterns

### 1. API Types
```typescript
// src/types/api.ts
export interface PaginationParams {
  page?: number
  limit?: number
  sort?: string
  order?: 'asc' | 'desc'
}

export interface PaginatedResponse<T> {
  data: T[]
  total: number
  page: number
  limit: number
  totalPages: number
}
```

### 2. Model Types
```typescript
// src/types/models.ts
export interface Client {
  id: number
  customer_code: string
  first_name: string
  last_name: string
  email?: string
  phone?: string
  created_at: string
  updated_at: string
}

export interface Policy {
  id: number
  policy_number: string
  client_id: number
  carrier: string
  policy_type: string
  effective_date: string
  expiry_date: string
  premium: number
  status: 'active' | 'pending' | 'cancelled'
}
```

### 3. Store Types
```typescript
// src/stores/client.ts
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
  
  actions: {
    async fetchClients(): Promise<void> {
      // ...
    }
  }
})
```

### 4. Composables
```typescript
// src/composables/useClients.ts
import { ref, computed } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import type { Client } from '@/types'

interface UseClientsReturn {
  clients: Ref<Client[]>
  loading: Ref<boolean>
  filteredClients: ComputedRef<Client[]>
  fetchClients: () => Promise<void>
  searchClients: (query: string) => void
}

export function useClients(): UseClientsReturn {
  const clients = ref<Client[]>([])
  const loading = ref(false)
  const searchQuery = ref('')
  
  const filteredClients = computed(() => {
    // ...
  })
  
  return {
    clients,
    loading,
    filteredClients,
    fetchClients,
    searchClients
  }
}
```

## Migration Checklist

- [ ] Phase 1: Setup TypeScript
  - [ ] Install dependencies
  - [ ] Create tsconfig.json
  - [ ] Rename vite.config.js → vite.config.ts
  - [ ] Rename main.js → main.ts
  - [ ] Update package.json scripts
  - [ ] Test build
  
- [ ] Phase 2: Type Definitions
  - [ ] Create src/types/index.ts
  - [ ] Define Client type
  - [ ] Define Policy type
  - [ ] Define Document type
  - [ ] Define AutoCoverage types (Driver, Vehicle, Coverage, Endorsement)
  - [ ] Define API response types
  - [ ] Define common utility types
  
- [ ] Phase 3: Services
  - [ ] Convert src/services/api.ts
  - [ ] Convert src/services/documentApi.ts
  - [ ] Add types to axios instances
  
- [ ] Phase 4: Stores
  - [ ] Convert client store
  - [ ] Convert policy store
  - [ ] Convert auth store
  
- [ ] Phase 5: Components (Priority Order)
  - [ ] High-priority components (most used)
    - [ ] ClientsTab.vue
    - [ ] PoliciesTab.vue
    - [ ] DocumentsTab.vue
    - [ ] AutoCoverageForm.vue
  - [ ] Medium-priority components
    - [ ] Navigation components
    - [ ] Dialog components
    - [ ] Form components
  - [ ] Low-priority components
    - [ ] Utility components
    - [ ] Layout components

## Tips for Migration

1. **Start Small**: Begin with utility functions and services
2. **Use `any` Temporarily**: It's okay to use `any` and refine types later
3. **Leverage Type Inference**: TypeScript can infer many types automatically
4. **Enable Strict Mode Gradually**: Start with loose settings, tighten as you go
5. **Use Type Guards**: For runtime type checking
6. **Document Complex Types**: Add JSDoc comments for complex interfaces
7. **Test Frequently**: Run `npm run build` often to catch type errors early

## TypeScript Features to Leverage

### Union Types
```typescript
type Status = 'active' | 'pending' | 'cancelled'
```

### Optional Properties
```typescript
interface Client {
  id: number
  email?: string  // Optional
}
```

### Generics
```typescript
async function fetchData<T>(url: string): Promise<T> {
  const response = await api.get<T>(url)
  return response.data
}
```

### Type Guards
```typescript
function isClient(obj: any): obj is Client {
  return 'customer_code' in obj && 'first_name' in obj
}
```

### Utility Types
```typescript
type PartialClient = Partial<Client>        // All properties optional
type ClientUpdate = Pick<Client, 'id' | 'email'>  // Subset of properties
type ReadonlyClient = Readonly<Client>      // All properties readonly
```

## Common Issues & Solutions

### Issue: "Cannot find module"
**Solution**: Add type definitions or create a `.d.ts` file

### Issue: "Property does not exist on type"
**Solution**: Define proper interface or use type assertion

### Issue: "Argument of type 'X' is not assignable to parameter of type 'Y'"
**Solution**: Check type compatibility, add type guards, or refine types

### Issue: "Type 'null' is not assignable to type"
**Solution**: Use union types (`Type | null`) or non-null assertion (`!`)

## Resources

- [TypeScript Handbook](https://www.typescriptlang.org/docs/handbook/intro.html)
- [Vue TypeScript Guide](https://vuejs.org/guide/typescript/overview.html)
- [Vite TypeScript Guide](https://vitejs.dev/guide/features.html#typescript)
- [Pinia TypeScript Guide](https://pinia.vuejs.org/core-concepts/state.html#typescript)

## Timeline Estimate

- **Basic Setup**: 1-2 hours
- **Type Definitions**: 2-4 hours
- **Services & Utils**: 4-8 hours
- **Stores**: 3-6 hours
- **Components**: 20-40 hours (depending on count and complexity)
- **Refinement & Strict Mode**: 5-10 hours

**Total**: 35-70 hours (can be done incrementally over weeks)

## Next Steps

1. Review this migration plan
2. Install TypeScript dependencies
3. Create baseline configuration
4. Start with type definitions
5. Convert services and utilities
6. Gradually migrate components

The beauty of this approach is that **your app continues working throughout the migration**. You can convert files one at a time without breaking existing functionality.
