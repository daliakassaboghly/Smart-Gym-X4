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
        
        api_key = settings.ABSTRACT_API_KEY
        url = f'https://emailreputation.abstractapi.com/v1/?api_key={api_key}&email={email}'
        
        try:
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('email_deliverability', {}).get('status') != 'deliverable':
                    raise ValidationError('This email address is not deliverable.')
                
                if not data.get('email_deliverability', {}).get('is_format_valid', False):
                    raise ValidationError('Invalid email format.')
                
                if not data.get('email_deliverability', {}).get('is_smtp_valid', False):
                    raise ValidationError('Email server is not responding.')
                
                if not data.get('email_deliverability', {}).get('is_mx_valid', False):
                    raise ValidationError('Email domain does not exist.')
                
                if data.get('email_quality', {}).get('is_disposable', False):
                    raise ValidationError('Disposable email addresses are not allowed.')
                
                score = data.get('email_quality', {}).get('score', 0)
                if score < 0.3:
                    raise ValidationError('Email quality is too low.')
                
                risk_status = data.get('email_risk', {}).get('address_risk_status', '')
                if risk_status == 'high':
                    raise ValidationError('This email address has high risk indicators.')
                
                breaches_count = data.get('email_breaches', {}).get('total_breaches', 0)
                if breaches_count > 5:
                    raise ValidationError(f'This email has been involved in {breaches_count} security breaches.')
                    
            else:
                error_msg = f"API request failed with status {response.status_code}"
                if response.status_code == 401:
                    error_msg = "Invalid API key"
                elif response.status_code == 429:
                    error_msg = "API rate limit exceeded"
                
                self.add_warning('email', f'Unable to fully verify email: {error_msg}')
        
        except requests.exceptions.Timeout:
            self.add_warning('email', 'Email verification timed out. Please try again.')
        
        except requests.RequestException as e:
            self.add_warning('email', f'Unable to verify email: {str(e)}')
        
        return email
    
    def add_warning(self, field, message):
        if not hasattr(self, '_warnings'):
            self._warnings = {}
        self._warnings[field] = message