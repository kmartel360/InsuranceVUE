# Insurance Client Management - Materio Frontend

## 🎉 Implementation Complete!

Your Insurance Client Management system now uses the **Materio Vuetify Admin Template** - a professional, production-ready Vue 3 admin dashboard.

## 🚀 Quick Start

The frontend is already running at: **http://localhost:3001**

### Prerequisites
- Flask backend running at http://localhost:5000
- Node.js installed

### Start Development Server
```bash
cd frontend-new
npm run dev
```

## 📁 Project Structure

```
frontend-new/
├── src/
│   ├── pages/
│   │   ├── clients.vue       # Client management (list, create, edit, delete)
│   │   ├── policies.vue      # Policy management (list, filter, view)
│   │   └── todos.vue         # Todo management (list, filter, toggle)
│   ├── services/
│   │   └── api.js            # Axios API client with Flask integration
│   ├── layouts/
│   │   └── components/
│   │       └── NavItems.vue  # Updated navigation menu
│   └── @core/                # Materio template core components
```

## ✨ Features Integrated

### Insurance Management Section (Top of Nav)
- **Clients** (`/clients`)
  - Server-side pagination with v-data-table-server
  - Advanced filtering (name, customer code, province, active status)
  - Create/Edit/Delete with form validation
  - Customer code must be exactly 6 digits
  - Click row to view details

- **Policies** (`/policies`)
  - Paginated policy list
  - Filter by policy number, customer code, status
  - View policy details
  - Navigate to client from policy

- **Todos** (`/todos`)
  - Task management with priority indicators
  - Quick-toggle completion checkbox
  - Filter by task, status, priority, customer code
  - Color-coded priorities (urgent=red, high=yellow, normal=blue, low=grey)

### Template Features
- **Modern UI**: Material Design 3 with Vuetify 3
- **Dark Mode**: Theme switcher in navbar
- **Responsive**: Mobile-friendly design
- **File-based Routing**: Automatic route generation from pages/
- **Auto-imports**: Components and APIs imported automatically
- **Icon Library**: Full Iconify icon set
- **TypeScript Support**: JavaScript version used for simplicity

## 🔧 Configuration

### API Proxy (vite.config.js)
```javascript
server: {
  port: 3000,
  proxy: {
    '/api': {
      target: 'http://localhost:5000',
      changeOrigin: true,
    },
  },
}
```

### API Service (src/services/api.js)
- Axios client with interceptors
- Automatic X-Operator header for audit logging
- Version conflict detection (optimistic locking)
- Query string builder for complex filters

## 🎨 Customization

### Theme Colors
Edit `src/plugins/vuetify/theme.js`:
```javascript
colors: {
  primary: '#1976D2',    // Change primary color
  secondary: '#424242',  // Change secondary color
  // ... more colors
}
```

### Navigation Menu
Edit `src/layouts/components/NavItems.vue` to add/remove menu items.

### Logo
Replace `src/assets/images/logo.svg` with your company logo.

## 📊 Available Pages (from Template)

In addition to your insurance management pages, the template includes:
- **Dashboard** (`/dashboard`) - Analytics dashboard with charts
- **Account Settings** (`/account-settings`) - User profile management
- **Form Layouts** (`/form-layouts`) - Various form examples
- **Tables** (`/tables`) - Table component examples
- **Cards** (`/cards`) - Card component examples
- **Typography** (`/typography`) - Typography styles
- **Icons** (`/icons`) - Icon library showcase

## 🔐 Next Steps

1. **Authentication**: Implement login/register using template's auth pages
   - `/login` and `/register` pages already exist
   - Connect to Flask-Security backend

2. **Client Detail Page**: Create `/clients/[customerCode].vue` for full client view with:
   - Policies tab
   - Todos tab
   - Merge functionality

3. **Policy Detail Page**: Create `/policies/[id].vue` for:
   - Full policy details
   - Event history with transaction types
   - Event management (create, delete, rebuild)

4. **Dashboard**: Customize `/dashboard.vue` with:
   - Total clients, policies, todos counts
   - Recent activity
   - Premium/commission charts
   - Upcoming todos

5. **User Management**: Add operator selection dialog
   - Store in localStorage
   - Display in UserProfile component
   - Send with every API request

## 🛠️ Build for Production

```bash
npm run build
```

Output will be in `dist/` directory. Serve with any static file server or integrate with Flask.

## 📦 Dependencies

Key packages:
- `vue@3.4.0` - Vue 3 framework
- `vuetify@3.7.0` - Material Design component library
- `vue-router@4.4.0` - Client-side routing
- `pinia@2.2.0` - State management
- `axios@1.7.0` - HTTP client
- `vite@5.4.0` - Fast build tool
- `@iconify` - Icon library

## 🎯 Differences from Simple Frontend

**Old frontend (frontend/)**: Basic Vue 3 + Vuetify setup
**New frontend (frontend-new/)**: Professional Materio template with:
- ✅ File-based routing system
- ✅ Auto-import for components and composables
- ✅ Advanced layout system with nav groups
- ✅ Built-in dark mode
- ✅ Better SCSS organization
- ✅ Professional UI patterns
- ✅ Dashboard and analytics components
- ✅ Ready-to-use form layouts
- ✅ Advanced card components
- ✅ Better typography system

## 🌐 URLs

- **Frontend**: http://localhost:3001
- **Backend API**: http://localhost:5000/api
- **Swagger Docs**: http://localhost:5000/apidocs

## 📝 License

Template: MIT License by ThemeSelection
Insurance Management Code: Your project license

---

**Template Credit**: [Materio Vuetify Admin Template Free](https://github.com/themeselection/materio-vuetify-vuejs-admin-template-free) by ThemeSelection
