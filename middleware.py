from django.shortcuts import redirect
from django.utils import timezone
from .models import Assinatura

class AssinaturaMiddleware:
    """Middleware para verificar se o usuário tem assinatura ativa"""
    
    def __init__(self, get_response):
        self.get_response = get_response
    
    def __call__(self, request):
        # URLs que não precisam de verificação
        urls_permitidas = [
            'login', 'cadastro', 'logout', 'inicio',
            'planos', 'pagamento_plano', 'pagamento_mpesa',
            'pagamento_mpesa_status', 'mpesa_callback', 'simular_callback',
            'admin', 'static', 'media'
        ]
        
        if request.user.is_authenticated:
            current_url = request.resolver_match.url_name if request.resolver_match else ''
            
            # Verificar se tem assinatura
            try:
                assinatura = Assinatura.objects.get(usuario=request.user)
                
                # Se a assinatura expirou
                if assinatura.data_expiracao <= timezone.now() and assinatura.status == 'ativa':
                    assinatura.status = 'expirada'
                    assinatura.save()
                
                # Se a assinatura NÃO está ativa (teste, expirada, etc), redirecionar para planos
                if assinatura.status != 'ativa':
                    if current_url not in urls_permitidas:
                        messages = request._messages
                        if messages:
                            from django.contrib import messages
                            messages.warning(request, 'Escolha um plano para acessar o sistema.')
                        return redirect('planos')
                        
            except Assinatura.DoesNotExist:
                # NÃO CRIAR ASSINATURA AUTOMATICAMENTE - apenas redirecionar para planos
                if current_url not in urls_permitidas:
                    from django.contrib import messages
                    messages.warning(request, 'Você precisa escolher um plano para acessar o sistema.')
                    return redirect('planos')
        
        response = self.get_response(request)
        return response