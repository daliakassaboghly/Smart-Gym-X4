import requests
from django import forms
from django.core.exceptions import ValidationError
from django.conf import settings

class ContactForm(forms.Form):
    name = forms.CharField(
        max_length=100, 
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter Name'
        })
    )
    
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'name@example.com'
        })
    )
    
    subject = forms.ChoiceField(
        choices=[
            ('general', 'General Inquiry'),
            ('coach', "I'm a Coach (Registration Help)"),
            ('gym_owner', "I'm a Gym Owner (Partnership)"),
            ('billing', 'Billing & Refunds'),
            ('technical', 'Technical Support'),
        ],
        required=True,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    
    message = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 5,
            'placeholder': 'How can we help you today?'
        }),
        required=True
    )
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        
        if not email or '@' not in email:
            raise ValidationError('Please enter a valid email address.')
        
        api_key = getattr(settings, 'ABSTRACT_API_KEY', None)
        
        if not api_key:
            self.add_warning('email', 'Email validation is temporarily unavailable.')
            return email
        
        url = f'https://emailreputation.abstractapi.com/v1/?api_key={api_key}&email={email}'
        
        try:
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                deliverability = data.get('email_deliverability', {})
                if deliverability.get('status') != 'deliverable':
                    raise ValidationError('This email address is not deliverable.')
                
                if not deliverability.get('is_format_valid', False):
                    raise ValidationError('Invalid email format.')
                
                if not deliverability.get('is_smtp_valid', False):
                    raise ValidationError('Email server is not responding.')
                
                quality = data.get('email_quality', {})
                if quality.get('is_disposable', False):
                    raise ValidationError('Disposable email addresses are not allowed.')
                
                risk = data.get('email_risk', {})
                if risk.get('address_risk_status') == 'high':
                    raise ValidationError('This email address has high risk indicators.')
                
                self.email_validation_data = {
                    'is_deliverable': True,
                    'is_disposable': quality.get('is_disposable', False),
                    'is_free_email': quality.get('is_free_email', False),
                    'quality_score': quality.get('score', 0),
                    'risk_level': risk.get('address_risk_status', 'unknown'),
                    'breaches_count': data.get('email_breaches', {}).get('total_breaches', 0),
                    'email_provider': data.get('email_sender', {}).get('email_provider_name', 'Unknown'),
                }
                
                if quality.get('is_free_email', False):
                    self.add_warning('email', 'Free email addresses may have lower deliverability rates.')
                    
            elif response.status_code == 401:
                self.add_warning('email', 'Email validation service is currently unavailable.')
                
            elif response.status_code == 429:
                self.add_warning('email', 'Too many validation requests. Please try again later.')
                
            else:
                self.add_warning('email', 'Unable to verify email at this time.')
        
        except requests.exceptions.Timeout:
            self.add_warning('email', 'Email verification timed out. Please try again.')
        
        except requests.RequestException:
            self.add_warning('email', 'Unable to connect to validation service.')
        
        return email
    
    def add_warning(self, field, message):
        if not hasattr(self, '_warnings'):
            self._warnings = {}
        self._warnings[field] = message