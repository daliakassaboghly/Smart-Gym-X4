import requests
from django.conf import settings
from typing import Dict, Tuple, Optional

class EmailValidator:
    
    def __init__(self):
        self.api_key = settings.ABSTRACT_API_KEY
        self.base_url = settings.ABSTRACT_API_BASE_URL
    
    def validate_email(self, email: str) -> Tuple[bool, Optional[str], Dict]:
        url = f'{self.base_url}?api_key={self.api_key}&email={email}'
        
        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            deliverability = data.get('email_deliverability', {})
            quality = data.get('email_quality', {})
            risk = data.get('email_risk', {})
            breaches = data.get('email_breaches', {})
            
            if deliverability.get('status') != 'deliverable':
                return False, 'Email is not deliverable', data
            
            if not deliverability.get('is_format_valid', False):
                return False, 'Invalid email format', data
            
            if not deliverability.get('is_smtp_valid', False):
                return False, 'Email server is not responding', data
            
            if quality.get('is_disposable', False):
                return False, 'Disposable email addresses are not allowed', data
            
            if risk.get('address_risk_status') == 'high':
                return False, 'Email has high risk indicators', data
            
            if breaches.get('total_breaches', 0) > 5:
                return False, f'Email has {breaches.get("total_breaches")} security breaches', data
            
            confidence_score = self._calculate_confidence_score(data)
            
            if confidence_score < 0.5:
                return False, 'Email has low confidence score', data
            
            return True, None, data
            
        except requests.exceptions.Timeout:
            return False, 'Email verification timed out', {}
        
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
                return False, 'Invalid API key', {}
            elif e.response.status_code == 429:
                return False, 'API rate limit exceeded', {}
            else:
                return False, f'API error: {str(e)}', {}
        
        except Exception as e:
            return False, f'Validation error: {str(e)}', {}
    
    def _calculate_confidence_score(self, data: Dict) -> float:
        score = 0.0
        
        if data.get('email_deliverability', {}).get('status') == 'deliverable':
            score += 0.3
        
        if data.get('email_deliverability', {}).get('is_smtp_valid', False):
            score += 0.2
        
        if not data.get('email_quality', {}).get('is_disposable', False):
            score += 0.2
        
        quality_score = data.get('email_quality', {}).get('score', 0)
        score += quality_score * 0.2
        
        if data.get('email_risk', {}).get('address_risk_status') == 'low':
            score += 0.1
        
        return min(score, 1.0)
    
    def get_email_details(self, data: Dict) -> Dict:
        return {
            'is_deliverable': data.get('email_deliverability', {}).get('status') == 'deliverable',
            'is_disposable': data.get('email_quality', {}).get('is_disposable', False),
            'is_free_email': data.get('email_quality', {}).get('is_free_email', False),
            'quality_score': data.get('email_quality', {}).get('score', 0),
            'risk_level': data.get('email_risk', {}).get('address_risk_status', 'unknown'),
            'breaches_count': data.get('email_breaches', {}).get('total_breaches', 0),
            'email_provider': data.get('email_sender', {}).get('email_provider_name', 'Unknown'),
            'domain_age_days': data.get('email_domain', {}).get('domain_age', 0),
        }