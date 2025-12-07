import requests
from django import forms
from django.core.exceptions import ValidationError
from django.conf import settings
from .models import User, Trainer


class ContactForm(forms.Form):
    name = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Enter your name'
        })
    )
    email = forms.EmailField(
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
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    message = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'form-control',
            'rows': 5,
            'placeholder': 'How can we help you today?'
        })
    )

    def clean_email(self):
        email = self.cleaned_data.get('email')
        if not email:
            return email

        if not getattr(settings, 'EMAIL_VALIDATION_ENABLED', False):
            return email

        api_key = settings.ABSTRACT_API_KEY
        if not api_key:
            return email

        try:
            url = f"https://emailvalidation.abstractapi.com/v1/?api_key={api_key}&email={email}"
            response = requests.get(url, timeout=8)
            data = response.json()

            if data.get('deliverability') == 'DELIVERABLE':
                return email

            free_domains = [
                'gmail.com', 'googlemail.com',
                'yahoo.com', 'ymail.com',
                'hotmail.com', 'outlook.com', 'live.com',
                'icloud.com', 'me.com', 'mac.com',
                'aol.com'
            ]
            domain = email.split('@')[-1].lower()
            if domain in free_domains:
                return email

            if data.get('is_disposable_email', {}).get('value', False):
                raise ValidationError('Disposable/temporary email addresses are not allowed.')

            if data.get('quality_score', 0) < 0.5:
                raise ValidationError('Email quality is too low. Please use a different email address.')

            return email

        except requests.RequestException:
            self.add_error(
                'email',
                'Unable to verify email at the moment, but your message will still be sent.'
            )
            return email

        except Exception:
            self.add_error(
                'email',
                'Email verification failed, but your message will be sent.'
            )
            return email
        
class ProfileUpdateForm(forms.ModelForm):
    full_name = forms.CharField(max_length=100, widget=forms.TextInput(attrs={'class': 'form-control'}))
    phone = forms.CharField(max_length=20, widget=forms.TextInput(attrs={'class': 'form-control'}))
    avatar = forms.ImageField(
        widget=forms.FileInput(attrs={'class': 'form-control'}),
        required=False
    )

    class Meta:
        model = User
        fields = ['full_name', 'phone', 'avatar']


class CoachProfileForm(forms.ModelForm):
    specialization = forms.CharField(
        max_length=100,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    bio = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 4})
    )

    class Meta:
        model = Trainer
        fields = ['specialization', 'bio']
