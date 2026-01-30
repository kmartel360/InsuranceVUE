// API Configuration
const API_BASE_URL = 'https://api.kmartel.com/api';
// For local development: const API_BASE_URL = 'http://localhost:5000/api';

Office.onReady((info) => {
    const { createApp } = Vue;
    
    createApp({
        data() {
            return {
                mode: 'read', // 'read' or 'compose'
                loading: true,
                senderEmail: '',
                client: null,
                documents: [],
                successMessage: '',
                errorMessage: '',
                savingEmail: false,
                authToken: null,
                emailSubject: '',
                todoNote: '',
                todoPriority: 'medium',
                todoCategory: 'follow_up',
                todoDueDate: '',
                creatingTodo: false,
                emailTemplates: [],
                emailTemplatesLoaded: false,
                emailTemplatesLastFetch: null,
                selectedTemplateKey: '',
                clientPolicies: [],
                selectedPolicyId: null,
                loadingTemplate: false,
                showTemplatePreview: false,
                previewedSubject: '',
                previewedBody: '',
                insertingTemplate: false
            };
        },
        
        async mounted() {
            // Determine if we're in read or compose mode
            this.mode = Office.context.mailbox.item.itemType === Office.MailboxEnums.ItemType.Message
                ? (Office.context.mailbox.item.dateTimeModified ? 'read' : 'compose')
                : 'compose';
            
            // Get email subject for todo pre-fill
            try {
                this.emailSubject = Office.context.mailbox.item.subject || 'Email';
            } catch (error) {
                this.emailSubject = 'Email';
            }
            
            // Get auth token from localStorage or prompt user to login
            this.authToken = localStorage.getItem('insurance_auth_token');
            
            if (!this.authToken) {
                this.showError('Please log in to the Insurance Management System first.');
                this.loading = false;
                return;
            }
            
            // Set default axios headers
            axios.defaults.headers.common['Authorization'] = `Bearer ${this.authToken}`;
            
            await this.initialize();
        },
        
        methods: {
            async initialize() {
                try {
                    // Get sender email
                    if (this.mode === 'read') {
                        const from = await this.getFrom();
                        this.senderEmail = from.emailAddress;
                    } else {
                        // In compose mode, get TO recipients
                        const recipients = await this.getRecipients();
                        if (recipients.length > 0) {
                            this.senderEmail = recipients[0].emailAddress;
                        }
                    }
                    
                    if (this.senderEmail) {
                        await this.lookupClient();
                        
                        // If client found and in compose mode, load documents and policies
                        if (this.client && this.mode === 'compose') {
                            await this.loadDocuments();
                            await this.loadClientPolicies();
                        }
                    }

                    // Load email templates (cached for 10 minutes)
                    await this.loadEmailTemplates();
                    
                } catch (error) {
                    console.error('Initialization error:', error);
                    this.showError('Failed to initialize: ' + error.message);
                } finally {
                    this.loading = false;
                }
            },
            
            getFrom() {
                return new Promise((resolve, reject) => {
                    Office.context.mailbox.item.from.getAsync((result) => {
                        if (result.status === Office.AsyncResultStatus.Succeeded) {
                            resolve(result.value);
                        } else {
                            reject(new Error(result.error.message));
                        }
                    });
                });
            },
            
            getRecipients() {
                return new Promise((resolve, reject) => {
                    Office.context.mailbox.item.to.getAsync((result) => {
                        if (result.status === Office.AsyncResultStatus.Succeeded) {
                            resolve(result.value);
                        } else {
                            reject(new Error(result.error.message));
                        }
                    });
                });
            },
            
            async lookupClient() {
                try {
                    const response = await axios.get(`${API_BASE_URL}/clients/lookup-by-email`, {
                        params: { email: this.senderEmail }
                    });
                    
                    if (response.data) {
                        this.client = response.data;
                    }
                } catch (error) {
                    console.error('Client lookup error:', error);
                    if (error.response && error.response.status !== 404) {
                        this.showError('Failed to lookup client: ' + (error.response?.data?.error || error.message));
                    }
                }
            },
            
            async loadDocuments() {
                if (!this.client) return;
                
                try {
                    const response = await axios.get(`${API_BASE_URL}/clients/${this.client.customer_code}/documents`);
                    this.documents = response.data.map(doc => ({
                        ...doc,
                        attaching: false
                    }));
                } catch (error) {
                    console.error('Documents load error:', error);
                    this.showError('Failed to load documents: ' + (error.response?.data?.error || error.message));
                }
            },
            
            async attachDocument(doc) {
                doc.attaching = true;
                this.clearMessages();
                
                try {
                    // Get the document URL from API
                    const downloadUrl = `${API_BASE_URL}/documents/${doc.id}/download`;
                    
                    // Attach to email
                    await this.addAttachment(downloadUrl, doc.filename);
                    
                    this.showSuccess(`Attached: ${doc.filename}`);
                } catch (error) {
                    console.error('Attach error:', error);
                    this.showError('Failed to attach document: ' + error.message);
                } finally {
                    doc.attaching = false;
                }
            },
            
            addAttachment(url, filename) {
                return new Promise((resolve, reject) => {
                    Office.context.mailbox.item.addFileAttachmentAsync(
                        url,
                        filename,
                        { asyncContext: null },
                        (result) => {
                            if (result.status === Office.AsyncResultStatus.Succeeded) {
                                resolve(result.value);
                            } else {
                                reject(new Error(result.error.message));
                            }
                        }
                    );
                });
            },
            
            async saveEmail() {
                if (!this.client) return;
                
                this.savingEmail = true;
                this.clearMessages();
                
                try {
                    // Get email details
                    const subject = await this.getSubject();
                    const body = await this.getBody();
                    const dateReceived = Office.context.mailbox.item.dateTimeCreated;
                    
                    // Save to API
                    await axios.post(`${API_BASE_URL}/clients/${this.client.customer_code}/emails`, {
                        subject: subject,
                        from: this.senderEmail,
                        date: dateReceived,
                        body: body,
                        message_id: Office.context.mailbox.item.itemId
                    });
                    
                    this.showSuccess('Email saved to client file successfully!');
                } catch (error) {
                    console.error('Save email error:', error);
                    this.showError('Failed to save email: ' + (error.response?.data?.error || error.message));
                } finally {
                    this.savingEmail = false;
                }
            },
            
            getSubject() {
                return new Promise((resolve) => {
                    resolve(Office.context.mailbox.item.subject);
                });
            },
            
            getBody() {
                return new Promise((resolve, reject) => {
                    Office.context.mailbox.item.body.getAsync(Office.CoercionType.Text, (result) => {
                        if (result.status === Office.AsyncResultStatus.Succeeded) {
                            resolve(result.value);
                        } else {
                            reject(new Error(result.error.message));
                        }
                    });
                });
            },
            
            showSuccess(message) {
                this.successMessage = message;
                this.errorMessage = '';
                setTimeout(() => {
                    this.successMessage = '';
                }, 5000);
            },
            
            showError(message) {
                this.errorMessage = message;
                this.successMessage = '';
            },
            
            clearMessages() {
                this.successMessage = '';
                this.errorMessage = '';
            },
            
            async createTodo() {
                if (!this.todoNote) {
                    this.showError('Please enter a task description');
                    return;
                }
                
                this.creatingTodo = true;
                this.clearMessages();
                
                try {
                    const todoData = {
                        note: this.todoNote,
                        priority: this.todoPriority,
                        category: this.todoCategory,
                        client_customer_code: this.client.customer_code
                    };
                    
                    // Add due date if provided
                    if (this.todoDueDate) {
                        todoData.follow_up_date = this.todoDueDate;
                    }
                    
                    await axios.post(
                        `${API_BASE_URL}/clients/${this.client.customer_code}/todos`,
                        todoData
                    );
                    
                    this.showSuccess('Todo created successfully!');
                    
                    // Reset form
                    this.todoNote = '';
                    this.todoPriority = 'medium';
                    this.todoCategory = 'follow_up';
                    this.todoDueDate = '';
                    
                } catch (error) {
                    console.error('Create todo error:', error);
             ,

            async loadEmailTemplates() {
                // Check if templates are cached and fresh (< 10 minutes old)
                const now = Date.now();
                if (this.emailTemplatesLoaded && this.emailTemplatesLastFetch && 
                    (now - this.emailTemplatesLastFetch) < 600000) {
                    return; // Use cached templates
                }

                try {
                    const response = await axios.get(`${API_BASE_URL}/email-templates`);
                    this.emailTemplates = response.data.data || [];
                    this.emailTemplatesLoaded = true;
                    this.emailTemplatesLastFetch = now;
                } catch (error) {
                    console.error('Error loading email templates:', error);
                    // Don't show error to user, templates are optional feature
                }
            },

            async loadClientPolicies() {
                if (!this.client) return;

                try {
                    const response = await axios.get(`${API_BASE_URL}/clients/${this.client.customer_code}/policies`);
                    const policies = response.data.data || response.data || [];
                    // Only include active policies
                    this.clientPolicies = policies.filter(p => p.is_active);
                    
                    // Auto-select most recent policy if available
                    if (this.clientPolicies.length > 0) {
                        this.selectedPolicyId = this.clientPolicies[0].id;
                    }
                } catch (error) {
                    console.error('Error loading client policies:', error);
                    this.clientPolicies = [];
                }
            },

            onTemplateSelected() {
                // Clear any previous errors
                this.clearMessages();
            },

            async previewTemplate() {
                if (!this.selectedTemplateKey) {
                    this.showError('Please select a template');
                    return;
                }

                this.loadingTemplate = true;
                this.clearMessages();

                try {
                    const previewData = {
                        customer_code: this.client.customer_code,
                        use_sample_data: false
                    };

                    // Include policy if selected
                    if (this.selectedPolicyId) {
                        previewData.policy_id = this.selectedPolicyId;
                    }

                    const response = await axios.post(
                        `${API_BASE_URL}/email-templates/${this.selectedTemplateKey}/preview`,
                        previewData
                    );

                    this.previewedSubject = response.data.subject || '';
                    this.previewedBody = response.data.body || '';
                    this.showTemplatePreview = true;

                } catch (error) {
                    console.error('Error previewing template:', error);
                    this.showError('Failed to preview template: ' + (error.response?.data?.error || error.message));
                } finally {
                    this.loadingTemplate = false;
                }
            },

            async insertTemplate() {
                this.insertingTemplate = true;

                try {
                    // Set subject
                    await new Promise((resolve, reject) => {
                        Office.context.mailbox.item.subject.setAsync(this.previewedSubject, (result) => {
                            if (result.status === Office.AsyncResultStatus.Succeeded) {
                                resolve();
                            } else {
                                reject(new Error(result.error.message));
                            }
                        });
                    });

                    // Set body
                    await new Promise((resolve, reject) => {
                        Office.context.mailbox.item.body.setAsync(
                            this.previewedBody,
                            { coercionType: Office.CoercionType.Text },
                            (result) => {
                                if (result.status === Office.AsyncResultStatus.Succeeded) {
                                    resolve();
                                } else {
                                    reject(new Error(result.error.message));
                                }
                            }
                        );
                    });

                    this.showTemplatePreview = false;
                    this.showSuccess('Template inserted successfully!');
                    
                    // Reset template selection
                    this.selectedTemplateKey = '';

                } catch (error) {
                    console.error('Error inserting template:', error);
                    this.showError('Failed to insert template: ' + error.message);
                } finally {
                    this.insertingTemplate = false;
                }
            }       this.showError('Failed to create todo: ' + (error.response?.data?.error || error.message));
                } finally {
                    this.creatingTodo = false;
                }
            }
        }
    }).mount('#app');
});
