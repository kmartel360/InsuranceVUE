"""
Section Processor for Modular Commercial Document System
Phase 2 - Backend Services

This module processes and validates section data:
1. Validates form data against component field schemas
2. Processes section-level data transformations
3. Aggregates component data into section format
4. Prepares data for template placeholder mapping

Reference: docs/MODULAR_DOCUMENT_SYSTEM_DESIGN.md (lines 837-900)
"""

from typing import Dict, List, Any, Tuple, Optional
import models
from app.extensions import db


class SectionProcessor:
    """
    Validates and processes section form data against component schemas.
    
    Handles:
    - Field validation (required fields, data types)
    - Component data aggregation
    - Section-level data transformation
    - Placeholder path construction
    """
    
    def __init__(self, section_code: str):
        """
        Initialize section processor.
        
        Args:
            section_code: Code of the section to process (e.g., 'business_info', 'operations')
        
        Raises:
            ValueError: If section not found
        """
        self.section = models.TemplateSection.query.filter_by(
            code=section_code, 
            is_active=True
        ).first()
        
        if not self.section:
            raise ValueError(f"Section '{section_code}' not found or inactive")
        
        self.code = section_code
        self.name = self.section.name
        self.components = self._load_components()
    
    def _load_components(self) -> List[Dict[str, Any]]:
        """
        Load components linked to this section.
        
        Returns:
            List of component dictionaries with full configuration
        """
        component_links = models.TemplateSectionComponents.query.filter_by(
            wizard_step_id=self.section.id
        ).order_by(models.TemplateSectionComponents.order_position).all()
        
        components = []
        for link in component_links:
            component = models.FormComponent.query.get(link.form_component_id)
            if component and component.is_active:
                components.append({
                    'component': component,
                    'order_position': link.order_position,
                    'is_required': link.is_required,
                    'conditional_logic': link.conditional_logic
                })
        
        return components
    
    def validate_data(self, data: Dict[str, Any]) -> Tuple[bool, List[str]]:
        """
        Validate form data against section's component schemas.
        
        Args:
            data: Dictionary of form data for this section
        
        Returns:
            Tuple of (is_valid, error_messages)
        
        Example:
            >>> processor = SectionProcessor('business_info')
            >>> data = {'broker_name': 'John Smith', 'insured_name': 'ABC Corp'}
            >>> is_valid, errors = processor.validate_data(data)
            >>> if not is_valid:
            ...     print(f"Errors: {errors}")
        """
        errors = []
        
        for comp_info in self.components:
            component = comp_info['component']
            is_required = comp_info['is_required']
            conditional_logic = comp_info['conditional_logic']
            
            # Check if component should be validated based on conditional logic
            if conditional_logic and not self._evaluate_condition(conditional_logic, data):
                continue
            
            # Validate component fields — form_data is keyed by FormComponent
            # code at the top level (e.g. form_data['broker_info'] = {...}),
            # so each component's own fields must be validated against its
            # own slice of data, not the whole section-level dict.
            field_schema = component.field_schema
            component_data = data.get(component.code, {}) if isinstance(data, dict) else {}
            component_errors = SectionProcessor._validate_component_fields(
                component.code,
                field_schema,
                component_data,
                is_required
            )
            
            errors.extend(component_errors)
        
        return len(errors) == 0, errors
    
    @staticmethod
    def _validate_component_fields(
        component_code: str,
        field_schema: Dict[str, Any],
        data: Dict[str, Any],
        component_required: bool
    ) -> List[str]:
        """
        Validate fields for a single component.
        
        Args:
            component_code: Component code for error messages
            field_schema: Field schema from FormComponent.field_schema
            data: Form data
            component_required: Whether this component is required in the section
        
        Returns:
            List of error messages
        """
        errors = []
        fields = field_schema.get('fields', [])
        
        for field in fields:
            field_name = field.get('name')
            field_label = field.get('label', field_name)
            field_required = field.get('required', False)
            field_type = field.get('type', 'text')
            
            # Check if field is required
            if field_required or (component_required and field_required):
                if field_name not in data or not data[field_name]:
                    errors.append(
                        f"{field_label} is required in {component_code}"
                    )
                    continue
            
            # Skip validation if field is empty and not required
            if field_name not in data or data[field_name] in [None, '']:
                continue
            
            # Type validation
            value = data[field_name]
            type_error = SectionProcessor._validate_field_type(field_name, field_label, value, field_type)
            if type_error:
                errors.append(type_error)
            
            # Additional validations
            if 'min' in field and isinstance(value, (int, float)):
                if value < field['min']:
                    errors.append(
                        f"{field_label} must be at least {field['min']}"
                    )
            
            if 'max' in field and isinstance(value, (int, float)):
                if value > field['max']:
                    errors.append(
                        f"{field_label} must be no more than {field['max']}"
                    )
            
            if 'min_length' in field and isinstance(value, str):
                if len(value) < field['min_length']:
                    errors.append(
                        f"{field_label} must be at least {field['min_length']} characters"
                    )
            
            if 'max_length' in field and isinstance(value, str):
                if len(value) > field['max_length']:
                    errors.append(
                        f"{field_label} must be no more than {field['max_length']} characters"
                    )
            
            if 'pattern' in field and isinstance(value, str):
                import re
                if not re.match(field['pattern'], value):
                    errors.append(
                        f"{field_label} format is invalid"
                    )
        
        return errors
    
    @staticmethod
    def _validate_field_type(
        field_name: str,
        field_label: str,
        value: Any,
        field_type: str
    ) -> Optional[str]:
        """
        Validate that value matches expected field type.
        
        Args:
            field_name: Field name
            field_label: Field label for error messages
            value: Field value
            field_type: Expected type (text, number, email, tel, date, etc.)
        
        Returns:
            Error message if validation fails, None otherwise
        """
        if field_type in ['number', 'currency']:
            if not isinstance(value, (int, float)):
                try:
                    float(value)
                except (ValueError, TypeError):
                    return f"{field_label} must be a number"
        
        elif field_type == 'email':
            if not isinstance(value, str) or '@' not in value:
                return f"{field_label} must be a valid email address"
        
        elif field_type == 'tel':
            if not isinstance(value, str):
                return f"{field_label} must be a phone number"
        
        elif field_type == 'date':
            if not isinstance(value, str):
                return f"{field_label} must be a date"
            # Could add more sophisticated date validation
        
        elif field_type == 'switch':
            if not isinstance(value, bool):
                return f"{field_label} must be true or false"
        
        elif field_type == 'select':
            # Value should match one of the options if options are defined
            # This would require passing field schema with options
            pass
        
        return None
    
    def _evaluate_condition(self, conditional_logic: Dict[str, Any], data: Dict[str, Any]) -> bool:
        """
        Evaluate conditional logic to determine if component should be included.
        
        Args:
            conditional_logic: Condition configuration (e.g., {'field': 'has_location', 'equals': true})
            data: Form data
        
        Returns:
            True if condition is met, False otherwise
        
        Example conditions:
            {'field': 'business_type', 'equals': 'contractor'}
            {'field': 'has_location', 'equals': true}
            {'field': 'revenue', 'greater_than': 1000000}
        """
        if not conditional_logic:
            return True
        
        field = conditional_logic.get('field')
        if not field:
            return True
        
        field_value = data.get(field)
        
        # Equals condition
        if 'equals' in conditional_logic:
            return field_value == conditional_logic['equals']
        
        # Not equals condition
        if 'not_equals' in conditional_logic:
            return field_value != conditional_logic['not_equals']
        
        # Greater than condition
        if 'greater_than' in conditional_logic:
            try:
                return float(field_value) > conditional_logic['greater_than']
            except (ValueError, TypeError):
                return False
        
        # Less than condition
        if 'less_than' in conditional_logic:
            try:
                return float(field_value) < conditional_logic['less_than']
            except (ValueError, TypeError):
                return False
        
        # In list condition
        if 'in' in conditional_logic:
            return field_value in conditional_logic['in']
        
        # Not in list condition
        if 'not_in' in conditional_logic:
            return field_value not in conditional_logic['not_in']
        
        # Default: include component
        return True
    
    def process_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process and transform section data for template filling.
        
        Performs:
        - Data cleaning
        - Type conversion
        - Placeholder path construction
        - Default value injection
        
        Args:
            data: Raw form data for this section
        
        Returns:
            Processed data ready for template engine
        
        Example:
            >>> processor = SectionProcessor('business_info')
            >>> raw_data = {'broker_name': 'John Smith', 'broker_phone': '555-1234'}
            >>> processed = processor.process_data(raw_data)
            >>> # Result can be nested: {'broker_info': {'name': '...', 'phone': '...'}}
        """
        processed = {}
        
        for comp_info in self.components:
            component = comp_info['component']
            conditional_logic = comp_info['conditional_logic']
            
            # Skip if conditional logic fails
            if conditional_logic and not self._evaluate_condition(conditional_logic, data):
                continue
            
            # Process component fields
            field_schema = component.field_schema
            placeholder_map = component.placeholder_map or {}
            
            for field in field_schema.get('fields', []):
                field_name = field.get('name')
                
                if field_name in data:
                    value = data[field_name]
                    
                    # Apply transformations
                    value = self._transform_value(value, field)
                    
                    # Map to placeholder path
                    if field_name in placeholder_map:
                        placeholder_path = placeholder_map[field_name]
                        self._set_nested_value(processed, placeholder_path, value)
                    else:
                        # Use field name as-is
                        processed[field_name] = value
                
                elif 'default' in field:
                    # Use default value
                    default_value = field['default']
                    processed[field_name] = default_value
        
        return processed
    
    def _transform_value(self, value: Any, field: Dict[str, Any]) -> Any:
        """
        Transform value based on field type and configuration.
        
        Args:
            value: Raw value
            field: Field configuration
        
        Returns:
            Transformed value
        """
        field_type = field.get('type', 'text')
        
        # Currency formatting
        if field_type == 'currency':
            try:
                num_value = float(value)
                return f"${num_value:,.2f}"
            except (ValueError, TypeError):
                return value
        
        # Number formatting
        if field_type == 'number':
            try:
                return float(value)
            except (ValueError, TypeError):
                return value
        
        # Boolean to Yes/No
        if field_type == 'switch':
            return 'Yes' if value else 'No'
        
        # Date formatting (could be enhanced)
        if field_type == 'date':
            # Keep as-is for now, could add date parsing/formatting
            return value
        
        # Default: return as-is
        return value
    
    def _set_nested_value(self, data: Dict[str, Any], path: str, value: Any):
        """
        Set value in nested dictionary using dot notation.
        
        Args:
            data: Target dictionary
            path: Dot-separated path (e.g., 'broker_info.name')
            value: Value to set
        """
        keys = path.split('.')
        current = data
        
        for key in keys[:-1]:
            if key not in current:
                current[key] = {}
            current = current[key]
        
        current[keys[-1]] = value
    
    def get_required_fields(self) -> List[Dict[str, str]]:
        """
        Get list of all required fields in this section.
        
        Returns:
            List of dicts with field info: {'component': '...', 'field': '...', 'label': '...'}
        
        Example:
            >>> processor = SectionProcessor('business_info')
            >>> required = processor.get_required_fields()
            >>> for field in required:
            ...     print(f"{field['label']} ({field['component']})")
        """
        required_fields = []
        
        for comp_info in self.components:
            component = comp_info['component']
            is_required = comp_info['is_required']
            
            field_schema = component.field_schema
            for field in field_schema.get('fields', []):
                if field.get('required', False) or (is_required and field.get('required', False)):
                    required_fields.append({
                        'component': component.code,
                        'component_name': component.name,
                        'field': field.get('name'),
                        'label': field.get('label', field.get('name')),
                        'type': field.get('type', 'text')
                    })
        
        return required_fields
    
    def get_section_schema(self) -> Dict[str, Any]:
        """
        Get complete schema for this section including all components.
        
        Returns:
            Dictionary with section and component schemas
        
        Example:
            >>> processor = SectionProcessor('business_info')
            >>> schema = processor.get_section_schema()
            >>> print(f"Section: {schema['name']}")
            >>> print(f"Components: {len(schema['components'])}")
        """
        return {
            'code': self.code,
            'name': self.name,
            'description': self.section.description,
            'category': self.section.category,
            'order_priority': self.section.order_priority,
            'components': [
                {
                    'code': comp_info['component'].code,
                    'name': comp_info['component'].name,
                    'section_type': comp_info['component'].section_type,
                    'vue_component_name': comp_info['component'].vue_component_name,
                    'field_schema': comp_info['component'].field_schema,
                    'placeholder_map': comp_info['component'].placeholder_map,
                    'order_position': comp_info['order_position'],
                    'is_required': comp_info['is_required'],
                    'conditional_logic': comp_info['conditional_logic']
                }
                for comp_info in self.components
            ],
            'placeholder_map': self.section.placeholder_map
        }


class ApplicationProcessor:
    """
    Processes complete application data across all sections.
    
    Orchestrates:
    - Multi-section validation
    - Coverage selection
    - Complete form data aggregation
    - Preparation for template filling
    """
    
    def __init__(self, application_type_id: int):
        """
        Initialize application processor.
        
        Args:
            application_type_id: ID of CoverageTemplate
        
        Raises:
            ValueError: If application type not found
        """
        self.app_type = models.CoverageTemplate.query.get(application_type_id)
        if not self.app_type:
            raise ValueError(f"Application type with ID {application_type_id} not found")

        # enabled_components holds FormComponent IDs (not TemplateSection codes —
        # see the doc comment on CoverageTemplate.enabled_components). Load the
        # components directly rather than going through SectionProcessor,
        # since form_data is keyed by FormComponent.code at the top level,
        # not by TemplateSection.
        self.enabled_component_ids = self.app_type.enabled_components or []
        self.components = {
            c.id: c for c in models.FormComponent.query.filter(
                models.FormComponent.id.in_(self.enabled_component_ids)
            ).all()
        } if self.enabled_component_ids else {}

        # is_required comes from the step-component link (TemplateSectionComponents.is_required)
        # — a component is treated as required if it's required on ANY step it's
        # linked to within this application type's section_config.
        step_ids = [
            s.get('step_id') for s in (self.app_type.section_config or {}).get('steps', [])
            if s.get('step_id')
        ]
        self.required_component_ids: set = set()
        if step_ids and self.components:
            links = models.TemplateSectionComponents.query.filter(
                models.TemplateSectionComponents.wizard_step_id.in_(step_ids),
                models.TemplateSectionComponents.form_component_id.in_(self.components.keys()),
                models.TemplateSectionComponents.is_required.is_(True),
            ).all()
            self.required_component_ids = {link.form_component_id for link in links}
    
    def validate_application(self, form_data: Dict[str, Any]) -> Tuple[bool, Dict[str, List[str]]]:
        """
        Validate complete application data.
        
        Args:
            form_data: Complete form data, keyed by FormComponent.code at the top level
        
        Returns:
            Tuple of (is_valid, errors_by_section)
        
        Example:
            >>> processor = ApplicationProcessor(application_type_id=1)
            >>> form_data = {
            ...     'broker_info': {'broker_name': 'John', ...},
            ...     'operations': {'revenue_breakdown': [...], ...}
            ... }
            >>> is_valid, errors = processor.validate_application(form_data)
        """
        errors_by_section = {}

        for component_id, component in self.components.items():
            is_required = component_id in self.required_component_ids
            component_data = form_data.get(component.code, {}) if isinstance(form_data, dict) else {}

            if is_required and not component_data:
                errors_by_section[component.code] = [
                    f"Section '{component.name}' is required"
                ]
                continue

            if component_data:
                errors = SectionProcessor._validate_component_fields(
                    component.code, component.field_schema, component_data, is_required
                )
                if errors:
                    errors_by_section[component.code] = errors

        return len(errors_by_section) == 0, errors_by_section
    
    def process_application(self, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process complete application data for document generation.
        
        Args:
            form_data: Complete form data
        
        Returns:
            Processed data ready for TemplateEngine
        """
        processed = {}

        for component in self.components.values():
            component_data = form_data.get(component.code, {}) if isinstance(form_data, dict) else {}
            if component_data:
                processed[component.code] = component_data

        return processed

