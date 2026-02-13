/**
 * Component Prop Type Definitions
 * 
 * Reusable types for Vue component props, forms, dialogs, tables, etc.
 */

import type { Component } from 'vue'
import type { Client, Policy, Driver, Vehicle, TodoItem } from './index'

// ==================== Dialog Props ====================

export interface BaseDialogProps {
  modelValue: boolean
  title?: string
  persistent?: boolean
  maxWidth?: string | number
  fullscreen?: boolean
}

export interface ConfirmDialogProps extends BaseDialogProps {
  message: string
  confirmText?: string
  cancelText?: string
  confirmColor?: string
  cancelColor?: string
  icon?: string
  iconColor?: string
  dangerous?: boolean
}

export interface FormDialogProps<T = any> extends BaseDialogProps {
  mode: 'create' | 'edit' | 'view'
  item?: T
  loading?: boolean
  errors?: Record<string, string>
}

export interface ClientDialogProps extends FormDialogProps<Client> {
  hideCustomerCode?: boolean
}

export interface PolicyDialogProps extends FormDialogProps<Policy> {
  clientId?: number
  carriers?: string[]
  policyTypes?: string[]
}

export interface DocumentUploadDialogProps extends BaseDialogProps {
  clientCustomerCode?: string
  policyId?: number
  documentType?: string
  categoryId?: number
  acceptedFileTypes?: string[]
  maxFileSize?: number
}

export interface GenerateDocumentDialogProps extends BaseDialogProps {
  clientCustomerCode?: string
  policyId?: number
  templateId?: number
}

// ==================== Form Validation ====================

export interface ValidationRule {
  (value: any): boolean | string
}

export interface FieldValidation {
  rules?: ValidationRule[]
  required?: boolean
  min?: number
  max?: number
  pattern?: RegExp
  custom?: (value: any) => boolean | string
}

export interface FormValidationState {
  valid: boolean
  errors: Record<string, string | null>
  touched: Record<string, boolean>
  dirty: boolean
}

export interface FormFieldError {
  field: string
  message: string
}

// ==================== Table/Grid Props ====================

export interface TableColumn<T = any> {
  key: string
  label: string
  sortable?: boolean
  filterable?: boolean
  width?: string | number
  align?: 'left' | 'center' | 'right'
  format?: (value: any, item: T) => string | number
  component?: Component
  cellClass?: string | ((item: T) => string)
  headerClass?: string
}

export interface TableProps<T = any> {
  items: T[]
  columns: TableColumn<T>[]
  loading?: boolean
  selectable?: boolean
  selectedItems?: T[]
  itemKey?: string
  sortBy?: string
  sortOrder?: 'asc' | 'desc'
  page?: number
  itemsPerPage?: number
  totalItems?: number
  showPagination?: boolean
  showSearch?: boolean
  searchPlaceholder?: string
  dense?: boolean
  hover?: boolean
  striped?: boolean
  emptyText?: string
}

export interface TableAction<T = any> {
  icon?: string
  label?: string
  color?: string
  tooltip?: string
  show?: (item: T) => boolean
  disabled?: (item: T) => boolean
  handler: (item: T) => void | Promise<void>
}

export interface TableBulkAction<T = any> {
  icon?: string
  label: string
  color?: string
  handler: (items: T[]) => void | Promise<void>
  confirm?: boolean
  confirmMessage?: string
}

// ==================== Select/Input Props ====================

export interface SelectOption<T = string | number> {
  value: T
  label: string
  disabled?: boolean
  icon?: string
  subtitle?: string
  group?: string
}

export interface AutocompleteProps<T = any> {
  modelValue: T | T[] | null
  items: SelectOption<T>[]
  label?: string
  placeholder?: string
  multiple?: boolean
  chips?: boolean
  clearable?: boolean
  searchable?: boolean
  loading?: boolean
  disabled?: boolean
  rules?: ValidationRule[]
  hint?: string
  persistentHint?: boolean
}

export interface DatePickerProps {
  modelValue: string | null
  label?: string
  placeholder?: string
  clearable?: boolean
  disabled?: boolean
  min?: string
  max?: string
  format?: string
  rules?: ValidationRule[]
  hint?: string
}

export interface FileInputProps {
  modelValue: File | File[] | null
  label?: string
  accept?: string
  multiple?: boolean
  maxSize?: number  // in bytes
  maxFiles?: number
  showSize?: boolean
  prependIcon?: string
  rules?: ValidationRule[]
  hint?: string
}

// ==================== Stepper Props ====================

export interface StepperStep {
  key: string
  number: number
  title: string
  subtitle?: string
  icon?: string
  component?: Component
  props?: Record<string, any>
  validation?: () => boolean | Promise<boolean>
  optional?: boolean
}

export interface StepperProps {
  modelValue: number
  steps: StepperStep[]
  altLabels?: boolean
  hideActions?: boolean
  editable?: boolean
  linear?: boolean
}

// ==================== Card Props ====================

export interface InfoCardProps {
  title: string
  subtitle?: string
  icon?: string
  iconColor?: string
  loading?: boolean
  elevation?: number
  outlined?: boolean
  flat?: boolean
}

export interface StatCardProps extends InfoCardProps {
  value: string | number
  change?: number
  changeLabel?: string
  trend?: 'up' | 'down' | 'neutral'
}

export interface ClientCardProps {
  client: Client
  showActions?: boolean
  showPolicies?: boolean
  compact?: boolean
}

export interface PolicyCardProps {
  policy: Policy
  showActions?: boolean
  showClient?: boolean
  compact?: boolean
}

// ==================== List Props ====================

export interface ListItemProps<T = any> {
  item: T
  title: string
  subtitle?: string
  icon?: string
  avatar?: string
  value?: any
  selected?: boolean
  disabled?: boolean
  actions?: TableAction<T>[]
}

export interface VirtualListProps<T = any> {
  items: T[]
  itemHeight: number
  height?: number
  buffer?: number
  component: Component
  itemProps?: (item: T) => Record<string, any>
}

// ==================== Filter Panel Props ====================

export interface FilterOption {
  key: string
  label: string
  type: 'text' | 'select' | 'date' | 'daterange' | 'number' | 'checkbox'
  options?: SelectOption[]
  multiple?: boolean
  placeholder?: string
  default?: any
}

export interface FilterPanelProps {
  filters: FilterOption[]
  modelValue: Record<string, any>
  showReset?: boolean
  showApply?: boolean
  inline?: boolean
}

// ==================== Breadcrumb Props ====================

export interface BreadcrumbItem {
  text: string
  to?: string
  disabled?: boolean
  icon?: string
}

export interface BreadcrumbProps {
  items: BreadcrumbItem[]
  divider?: string
  large?: boolean
}

// ==================== Alert/Snackbar Props ====================

export interface AlertProps {
  type: 'info' | 'success' | 'warning' | 'error'
  title?: string
  message: string
  dismissible?: boolean
  icon?: string
  prominent?: boolean
  border?: 'left' | 'right' | 'top' | 'bottom'
}

export interface SnackbarState {
  show: boolean
  message: string
  color?: string
  timeout?: number
  action?: {
    label: string
    handler: () => void
  }
}

// ==================== Timeline Props ====================

export interface TimelineItem {
  id: string | number
  timestamp: string
  title: string
  subtitle?: string
  description?: string
  icon?: string
  iconColor?: string
  type?: 'info' | 'success' | 'warning' | 'error'
  user?: string
}

export interface TimelineProps {
  items: TimelineItem[]
  dense?: boolean
  reverse?: boolean
  side?: 'left' | 'right'
}

// ==================== Chart Props ====================

export interface ChartSeries {
  name: string
  data: number[]
  color?: string
  type?: 'line' | 'bar' | 'area'
}

export interface ChartOptions {
  chart?: Record<string, any>
  xaxis?: {
    categories?: string[]
    title?: string
  }
  yaxis?: {
    title?: string
    labels?: Record<string, any>
  }
  colors?: string[]
  legend?: Record<string, any>
  tooltip?: Record<string, any>
}

export interface ChartProps {
  series: ChartSeries[]
  options?: ChartOptions
  type?: 'line' | 'bar' | 'area' | 'pie' | 'donut'
  height?: number | string
  width?: number | string
}

// ==================== Driver/Vehicle Form Props ====================

export interface DriverFormProps {
  modelValue: Driver
  readonly?: boolean
  showAdvanced?: boolean
  errors?: Record<string, string>
}

export interface VehicleFormProps {
  modelValue: Vehicle
  drivers?: Driver[]
  readonly?: boolean
  showAdvanced?: boolean
  errors?: Record<string, string>
}

// ==================== Navigation Props ====================

export interface NavItem {
  title: string
  icon?: string
  to?: string
  children?: NavItem[]
  badge?: string | number
  badgeColor?: string
  divider?: boolean
  heading?: boolean
  disabled?: boolean
  action?: () => void
}

export interface NavDrawerProps {
  modelValue: boolean
  items: NavItem[]
  rail?: boolean
  permanent?: boolean
  temporary?: boolean
  width?: number
}

// ==================== Menu Props ====================

export interface MenuItem {
  title: string
  icon?: string
  value?: any
  disabled?: boolean
  divider?: boolean
  action?: () => void
  children?: MenuItem[]
}

export interface ContextMenuProps {
  modelValue: boolean
  items: MenuItem[]
  x?: number
  y?: number
  activator?: string | Element
}

// ==================== Todo Item Props ====================

export interface TodoItemProps {
  todo: TodoItem
  showClient?: boolean
  compact?: boolean
  editable?: boolean
}

export interface TodoListProps {
  todos: TodoItem[]
  groupBy?: 'priority' | 'category' | 'date' | 'client'
  showCompleted?: boolean
  editable?: boolean
  selectable?: boolean
}

// ==================== Empty State Props ====================

export interface EmptyStateProps {
  icon?: string
  title: string
  subtitle?: string
  actionText?: string
  actionIcon?: string
  action?: () => void
}
