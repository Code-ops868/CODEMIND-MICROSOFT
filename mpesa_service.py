import requests
import json
import base64
from datetime import datetime
from decouple import config
import uuid

class MPESAService:
    """Serviço de integração com M-PESA"""
    
    def __init__(self):
        self.consumer_key = config('MPESA_CONSUMER_KEY')
        self.consumer_secret = config('MPESA_CONSUMER_SECRET')
        self.shortcode = config('MPESA_BUSINESS_SHORTCODE')
        self.passkey = config('MPESA_PASSKEY')
        self.callback_url = config('MPESA_CALLBACK_URL')
        self.environment = config('MPESA_ENVIRONMENT', default='sandbox')
        
        # URLs base
        if self.environment == 'sandbox':
            self.base_url = 'https://sandbox.safaricom.co.ke'
        else:
            self.base_url = 'https://api.safaricom.co.ke'
    
    def get_access_token(self):
        """Obter token de acesso OAuth"""
        auth = base64.b64encode(
            f"{self.consumer_key}:{self.consumer_secret}".encode()
        ).decode()
        
        headers = {
            'Authorization': f'Basic {auth}'
        }
        
        try:
            response = requests.get(
                f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials",
                headers=headers,
                timeout=30
            )
            response.raise_for_status()
            data = response.json()
            return data.get('access_token')
        except Exception as e:
            print(f"Erro ao obter token: {e}")
            return None
    
    def stk_push(self, telefone, valor, referencia):
        """Iniciar transação STK Push"""
        access_token = self.get_access_token()
        if not access_token:
            return {'error': 'Não foi possível obter token de acesso'}
        
        # Formatar telefone (remover caracteres não numéricos)
        telefone_limpo = ''.join(filter(str.isdigit, telefone))
        if telefone_limpo.startswith('258'):
            telefone_limpo = telefone_limpo[3:]
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password = base64.b64encode(
            f"{self.shortcode}{self.passkey}{timestamp}".encode()
        ).decode()
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'BusinessShortCode': self.shortcode,
            'Password': password,
            'Timestamp': timestamp,
            'TransactionType': 'CustomerPayBillOnline',
            'Amount': int(valor),
            'PartyA': f"258{telefone_limpo}",
            'PartyB': self.shortcode,
            'PhoneNumber': f"258{telefone_limpo}",
            'CallBackURL': self.callback_url,
            'AccountReference': referencia,
            'TransactionDesc': f'Pagamento Plano {referencia}'
        }
        
        try:
            response = requests.post(
                f"{self.base_url}/mpesa/stkpush/v1/processrequest",
                headers=headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Erro no STK Push: {e}")
            return {'error': str(e)}
    
    def verificar_status(self, checkout_request_id):
        """Verificar status da transação"""
        access_token = self.get_access_token()
        if not access_token:
            return {'error': 'Não foi possível obter token de acesso'}
        
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        password = base64.b64encode(
            f"{self.shortcode}{self.passkey}{timestamp}".encode()
        ).decode()
        
        headers = {
            'Authorization': f'Bearer {access_token}',
            'Content-Type': 'application/json'
        }
        
        payload = {
            'BusinessShortCode': self.shortcode,
            'Password': password,
            'Timestamp': timestamp,
            'CheckoutRequestID': checkout_request_id
        }
        
        try:
            response = requests.post(
                f"{self.base_url}/mpesa/stkpushquery/v1/query",
                headers=headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"Erro ao verificar status: {e}")
            return {'error': str(e)}