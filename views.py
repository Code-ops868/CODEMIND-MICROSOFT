from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.http import JsonResponse
from django.db.models import Sum, Count
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from datetime import date, datetime, timedelta
import uuid
import json
from decimal import Decimal

from .models import (
    Parcela, Pagamento, Emprestimo, Cliente, PerfilUsuario,
    Assinatura, Plano, PagamentoAssinatura, TransacaoMPESA
)
from .mpesa_service import MPESAService
from .forms import CadastroForm, LoginForm


# ============================================
# PÁGINAS PÚBLICAS
# ============================================

def inicio(request):
    return render(request, 'inicio.html')
# login view
def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        form = LoginForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            senha = form.cleaned_data['senha']
            lembrar = form.cleaned_data['lembrar']
            
            try:
                user = User.objects.get(email=email)
                user_authenticated = authenticate(request, username=user.username, password=senha)
                
                if user_authenticated:
                    login(request, user_authenticated)
                    if not lembrar:
                        request.session.set_expiry(0)
                    
                    # ✅ VERIFICAR ASSINATURA
                    try:
                        assinatura = Assinatura.objects.get(usuario=user_authenticated)
                        if assinatura.status != 'ativa':
                            messages.info(request, 'Escolha um plano para acessar o sistema.')
                            return redirect('planos')
                    except Assinatura.DoesNotExist:
                        # NÃO CRIAR ASSINATURA - apenas redirecionar para planos
                        messages.info(request, 'Escolha um plano para acessar o sistema.')
                        return redirect('planos')
                    
                    messages.success(request, f'Bem-vindo de volta, {user.first_name or user.username}!')
                    return redirect('dashboard')
                else:
                    messages.error(request, 'Senha incorreta.')
            except User.DoesNotExist:
                messages.error(request, 'E-mail não cadastrado.')
        else:
            for error in form.errors.values():
                messages.error(request, error)
        
        return render(request, 'auth/login.html', {'form': form})
    
    form = LoginForm()
    return render(request, 'auth/login.html', {'form': form})
#======cadastro================
def cadastro_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    
    if request.method == 'POST':
        first_name = request.POST.get('first_name', '').strip()
        last_name = request.POST.get('last_name', '').strip()
        email = request.POST.get('email', '').strip().lower()
        telefone = request.POST.get('telefone', '').strip()
        senha1 = request.POST.get('senha1', '')
        senha2 = request.POST.get('senha2', '')
        termos = request.POST.get('termos')
        
        if not termos:
            messages.error(request, 'Você deve aceitar os termos de uso.')
            return render(request, 'auth/cadastro.html')
        
        if not first_name or not last_name:
            messages.error(request, 'Nome e sobrenome são obrigatórios.')
            return render(request, 'auth/cadastro.html')
        
        if not email:
            messages.error(request, 'E-mail é obrigatório.')
            return render(request, 'auth/cadastro.html')
        
        if not telefone:
            messages.error(request, 'Telefone é obrigatório.')
            return render(request, 'auth/cadastro.html')
        
        if senha1 != senha2:
            messages.error(request, 'As senhas não conferem.')
            return render(request, 'auth/cadastro.html')
        
        if len(senha1) < 6:
            messages.error(request, 'A senha deve ter no mínimo 6 caracteres.')
            return render(request, 'auth/cadastro.html')
        
        if User.objects.filter(email=email).exists():
            messages.error(request, 'Este e-mail já está cadastrado.')
            return render(request, 'auth/cadastro.html')
        
        username_base = email.split('@')[0]
        username = username_base
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{username_base}{counter}"
            counter += 1
        
        try:
            user = User.objects.create_user(
                username=username,
                email=email,
                password=senha1,
                first_name=first_name,
                last_name=last_name
            )
            
            PerfilUsuario.objects.create(user=user, telefone=telefone)
            
            # ❌ NÃO CRIAR ASSINATURA AQUI
            # A assinatura só será criada após o pagamento
            
            messages.success(request, f'✅ Cadastro realizado com sucesso, {first_name}! Faça login para continuar.')
            return redirect('login')
        except Exception as e:
            messages.error(request, f'Erro ao criar conta: {str(e)}')
            return render(request, 'auth/cadastro.html')
    
    return render(request, 'auth/cadastro.html')
#Logout views
def logout_view(request):
    logout(request)
    messages.success(request, 'Logout realizado com sucesso!')
    return redirect('inicio')


# ============================================
# DECORATOR PARA VERIFICAR ASSINATURA
# ============================================

def verificar_assinatura(view_func):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        
        try:
            assinatura = Assinatura.objects.get(usuario=request.user)
            if assinatura.status in ['teste', 'expirada']:
                messages.warning(request, 'Escolha um plano para acessar o sistema.')
                return redirect('planos')
        except Assinatura.DoesNotExist:
            data_expiracao = timezone.now() + timedelta(days=7)
            Assinatura.objects.create(
                usuario=request.user,
                status='teste',
                data_expiracao=data_expiracao
            )
            messages.warning(request, 'Período de teste de 7 dias ativado! Escolha um plano para continuar.')
            return redirect('planos')
        
        return view_func(request, *args, **kwargs)
    return wrapper


# ============================================
# PÁGINAS PROTEGIDAS (requerem assinatura ativa)
# ============================================

@login_required
@verificar_assinatura
def dashboard(request):
    usuario = request.user
    hoje = date.today()
    
    total_clientes = Cliente.objects.filter(usuario=usuario).count()
    emprestimos_ativos = Emprestimo.objects.filter(usuario=usuario, status='ativo').count()
    total_emprestado = Emprestimo.objects.filter(usuario=usuario).aggregate(Sum('valor'))['valor__sum'] or 0
    
    inicio_mes = datetime(hoje.year, hoje.month, 1).date()
    recebido_mes = Pagamento.objects.filter(
        parcela__emprestimo__usuario=usuario,
        data_pagamento__date__gte=inicio_mes
    ).aggregate(Sum('valor'))['valor__sum'] or 0
    
    ultimos_emprestimos = Emprestimo.objects.filter(usuario=usuario).select_related('cliente').order_by('-criado_em')[:5]
    proximas_parcelas = Parcela.objects.filter(
        emprestimo__usuario=usuario,
        status='pendente',
        data_vencimento__gte=hoje
    ).select_related('emprestimo__cliente').order_by('data_vencimento')[:5]
    
    status_data = Emprestimo.objects.filter(usuario=usuario).values('status').annotate(total=Count('id'))
    monthly_labels = []
    monthly_data = []
    for i in range(5, -1, -1):
        data = hoje - timedelta(days=30*i)
        monthly_labels.append(data.strftime('%b/%Y'))
        total = Emprestimo.objects.filter(
            usuario=usuario,
            data_contrato__year=data.year,
            data_contrato__month=data.month
        ).aggregate(Sum('valor'))['valor__sum'] or 0
        monthly_data.append(float(total))
    
    context = {
        'total_clientes': total_clientes,
        'emprestimos_ativos': emprestimos_ativos,
        'total_emprestado': total_emprestado,
        'recebido_mes': recebido_mes,
        'ultimos_emprestimos': ultimos_emprestimos,
        'proximas_parcelas': proximas_parcelas,
        'status_labels': [dict(Emprestimo.STATUS_CHOICES).get(s['status'], s['status']) for s in status_data],
        'status_data': [s['total'] for s in status_data],
        'monthly_labels': monthly_labels,
        'monthly_data': monthly_data,
    }
    return render(request, 'core/dashboard.html', context)


# ============================================
# PLANOS E ASSINATURAS
# ============================================

def planos(request):
    planos_lista = Plano.objects.all()
    assinatura = None
    dias_restantes = 0
    
    if request.user.is_authenticated:
        try:
            assinatura = Assinatura.objects.get(usuario=request.user)
            dias_restantes = max(0, (assinatura.data_expiracao - timezone.now()).days)
        except Assinatura.DoesNotExist:
            pass
    
    context = {
        'assinatura': assinatura,
        'dias_restantes': dias_restantes,
        'planos': planos_lista,
    }
    return render(request, 'planos/lista.html', context)


@login_required
def pagamento_plano(request, plano_nome):
    try:
        plano = Plano.objects.get(nome=plano_nome)
    except Plano.DoesNotExist:
        messages.error(request, 'Plano não encontrado.')
        return redirect('planos')
    
    return redirect('pagamento_mpesa', plano_nome=plano_nome)

@login_required
def pagamento_mpesa(request, plano_nome):
    try:
        plano = Plano.objects.get(nome=plano_nome)
    except Plano.DoesNotExist:
        messages.error(request, 'Plano não encontrado.')
        return redirect('planos')
    
    if request.method == 'POST':
        telefone = request.POST.get('telefone')
        
        if not telefone:
            messages.error(request, 'Número de telefone é obrigatório.')
            return render(request, 'planos/pagamento_mpesa.html', {'plano': plano})
        
        referencia = f"PLANO-{plano.nome.upper()}-{uuid.uuid4().hex[:8].upper()}"
        
        # Criar transação pendente
        transacao = TransacaoMPESA.objects.create(
            usuario=request.user,
            plano=plano,
            valor=plano.valor,
            telefone=telefone,
            referencia=referencia,
            status='pendente',
            checkout_request_id=None,
            merchant_request_id=None
        )
        
        # Iniciar STK Push real
        mpesa = MPESAService()
        response = mpesa.stk_push(telefone, float(plano.valor), referencia)
        
        if response.get('error'):
            transacao.status = 'falhou'
            transacao.resultado = str(response)
            transacao.save()
            messages.error(request, f'Erro ao iniciar pagamento: {response.get("error")}')
            return render(request, 'planos/pagamento_mpesa.html', {'plano': plano})
        
        # Atualizar transação com IDs da requisição
        transacao.checkout_request_id = response.get('CheckoutRequestID')
        transacao.merchant_request_id = response.get('MerchantRequestID')
        transacao.status = 'processando'
        transacao.save()
        
        messages.info(request, f'Pagamento iniciado. Confirme no seu telefone {telefone}')
        return redirect('pagamento_mpesa_status', transacao_id=transacao.id)
    
    return render(request, 'planos/pagamento_mpesa.html', {'plano': plano})

@login_required
def pagamento_mpesa_status(request, transacao_id):
    transacao = get_object_or_404(TransacaoMPESA, id=transacao_id, usuario=request.user)
    
    if transacao.status == 'sucesso':
        messages.success(request, 'Pagamento confirmado! Sua assinatura foi ativada.')
        return redirect('dashboard')
    
    if transacao.status == 'falhou':
        messages.error(request, 'Pagamento falhou. Tente novamente.')
        return redirect('planos')
    
    if transacao.checkout_request_id and not transacao.checkout_request_id.startswith('SIM_'):
        mpesa = MPESAService()
        status_response = mpesa.verificar_status(transacao.checkout_request_id)
        
        if status_response.get('ResultCode') == '0':
            transacao.status = 'sucesso'
            transacao.resultado = json.dumps(status_response)
            transacao.save()
            ativar_assinatura(request.user, transacao.plano)
            messages.success(request, 'Pagamento confirmado! Sua assinatura foi ativada.')
            return redirect('dashboard')
        elif status_response.get('ResultCode') == '1037':
            messages.info(request, 'Pagamento ainda em processamento. Aguarde a confirmação.')
    
    return render(request, 'planos/status_mpesa.html', {'transacao': transacao})

#Ativar assinatura
def ativar_assinatura(usuario, plano):
    """Ativar assinatura do usuário após pagamento confirmado"""
    # Cria ou atualiza a assinatura
    assinatura, created = Assinatura.objects.update_or_create(
        usuario=usuario,
        defaults={
            'status': 'ativa',
            'plano': plano,
            'data_inicio': timezone.now(),
            'data_expiracao': timezone.now() + timedelta(days=plano.duracao_dias),
            'data_pagamento': timezone.now(),
        }
    )
    return assinatura
# view confirmar pagamento
@login_required
def confirmar_pagamento(request, pagamento_id):
    pagamento = get_object_or_404(PagamentoAssinatura, id=pagamento_id)
    
    if request.user.is_staff:
        pagamento.status = 'pago'
        pagamento.save()
        
        assinatura, created = Assinatura.objects.get_or_create(usuario=pagamento.usuario)
        assinatura.plano = pagamento.plano
        assinatura.status = 'ativa'
        assinatura.data_inicio = timezone.now()
        assinatura.data_expiracao = timezone.now() + timedelta(days=pagamento.plano.duracao_dias)
        assinatura.data_pagamento = timezone.now()
        assinatura.save()
        
        messages.success(request, f'Pagamento confirmado! Assinatura ativada.')
    
    return redirect('admin:index')


@csrf_exempt
def mpesa_callback(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            callback_data = data.get('Body', {}).get('stkCallback', {})
            
            result_code = callback_data.get('ResultCode')
            checkout_request_id = callback_data.get('CheckoutRequestID')
            
            if result_code == '0':
                transacao = TransacaoMPESA.objects.filter(
                    checkout_request_id=checkout_request_id
                ).first()
                
                if transacao and transacao.status != 'sucesso':
                    transacao.status = 'sucesso'
                    transacao.resultado = json.dumps(callback_data)
                    transacao.save()
                    ativar_assinatura(transacao.usuario, transacao.plano)
                    
            return JsonResponse({'ResultCode': 0, 'ResultDesc': 'Success'})
        except Exception as e:
            return JsonResponse({'ResultCode': 1, 'ResultDesc': str(e)})
    
    return JsonResponse({'ResultCode': 1, 'ResultDesc': 'Method not allowed'})


@login_required
def simular_callback(request, transacao_id):
    transacao = get_object_or_404(TransacaoMPESA, id=transacao_id)
    
    transacao.status = 'sucesso'
    transacao.save()
    
    ativar_assinatura(transacao.usuario, transacao.plano)
    
    return JsonResponse({'status': 'sucesso', 'mensagem': 'Pagamento simulado com sucesso'})


# ============================================
# CLIENTES
# ============================================

@login_required
@verificar_assinatura
def lista_clientes(request):
    clientes = Cliente.objects.filter(usuario=request.user)
    return render(request, 'clientes/lista.html', {'clientes': clientes})


@login_required
@verificar_assinatura
def cliente_cadastrar(request):
    if request.method == 'POST':
        nome = request.POST.get('nome', '').strip()
        email = request.POST.get('email', '').strip()
        telefone = request.POST.get('telefone', '').strip()
        renda_mensal = request.POST.get('renda_mensal', '').replace('.', '').replace(',', '.')
        data_nascimento = request.POST.get('data_nascimento', '')
        endereco = request.POST.get('endereco', '').strip()
        observacoes = request.POST.get('observacoes', '').strip()
        
        if not nome:
            messages.error(request, 'Nome é obrigatório.')
            return render(request, 'clientes/formulario.html')
        
        if not telefone:
            messages.error(request, 'Telefone é obrigatório.')
            return render(request, 'clientes/formulario.html')
        
        cliente = Cliente.objects.create(
            usuario=request.user,
            nome=nome,
            email=email if email else None,
            telefone=telefone,
            renda_mensal=float(renda_mensal) if renda_mensal else None,
            data_nascimento=data_nascimento if data_nascimento else None,
            endereco=endereco if endereco else None,
            observacoes=observacoes if observacoes else None
        )
        
        messages.success(request, f'Cliente "{nome}" cadastrado com sucesso!')
        return redirect('clientes')
    
    return render(request, 'clientes/formulario.html')


@login_required
@verificar_assinatura
def cliente_editar(request, id):
    cliente = get_object_or_404(Cliente, id=id, usuario=request.user)
    
    if request.method == 'POST':
        cliente.nome = request.POST.get('nome', '').strip()
        cliente.email = request.POST.get('email', '').strip() or None
        cliente.telefone = request.POST.get('telefone', '').strip()
        renda = request.POST.get('renda_mensal', '').replace('.', '').replace(',', '.')
        cliente.renda_mensal = float(renda) if renda else None
        cliente.data_nascimento = request.POST.get('data_nascimento', '') or None
        cliente.endereco = request.POST.get('endereco', '').strip() or None
        cliente.observacoes = request.POST.get('observacoes', '').strip() or None
        cliente.save()
        
        messages.success(request, f'Cliente "{cliente.nome}" atualizado com sucesso!')
        return redirect('clientes')
    
    return render(request, 'clientes/formulario.html', {'cliente': cliente})


@login_required
@verificar_assinatura
def cliente_excluir(request, id):
    cliente = get_object_or_404(Cliente, id=id, usuario=request.user)
    nome = cliente.nome
    cliente.delete()
    messages.success(request, f'Cliente "{nome}" excluído com sucesso!')
    return redirect('clientes')


# ============================================
# EMPRÉSTIMOS
# ============================================

@login_required
@verificar_assinatura
def lista_emprestimos(request):
    emprestimos = Emprestimo.objects.filter(usuario=request.user).select_related('cliente')
    clientes = Cliente.objects.filter(usuario=request.user)
    
    status = request.GET.get('status')
    cliente_id = request.GET.get('cliente')
    data_inicio = request.GET.get('data_inicio')
    data_fim = request.GET.get('data_fim')
    
    if status:
        emprestimos = emprestimos.filter(status=status)
    if cliente_id:
        emprestimos = emprestimos.filter(cliente_id=cliente_id)
    if data_inicio:
        emprestimos = emprestimos.filter(data_contrato__gte=data_inicio)
    if data_fim:
        emprestimos = emprestimos.filter(data_contrato__lte=data_fim)
    
    return render(request, 'emprestimo/lista.html', {'emprestimos': emprestimos, 'clientes': clientes})


@login_required
@verificar_assinatura
def emprestimo_cadastrar(request):
    if request.method == 'POST':
        cliente_id = request.POST.get('cliente')
        valor = request.POST.get('valor')
        taxa_juros = request.POST.get('taxa_juros')
        quantidade_parcelas = request.POST.get('quantidade_parcelas')
        data_primeiro_vencimento = request.POST.get('data_primeiro_vencimento')
        tipo_juros = request.POST.get('tipo_juros')
        
        if not all([cliente_id, valor, taxa_juros, quantidade_parcelas, data_primeiro_vencimento]):
            messages.error(request, 'Todos os campos são obrigatórios.')
            clientes = Cliente.objects.filter(usuario=request.user)
            return render(request, 'emprestimo/formulario.html', {'clientes': clientes})
        
        valor_limpo = valor.replace('.', '').replace(',', '.')
        cliente = get_object_or_404(Cliente, id=cliente_id, usuario=request.user)
        data_vencimento = datetime.strptime(data_primeiro_vencimento, '%Y-%m-%d').date()
        
        emprestimo = Emprestimo.objects.create(
            usuario=request.user,
            cliente=cliente,
            valor=float(valor_limpo),
            taxa_juros=float(taxa_juros),
            quantidade_parcelas=int(quantidade_parcelas),
            data_primeiro_vencimento=data_vencimento,
            tipo_juros=tipo_juros,
            status='ativo'
        )
        
        gerar_parcelas(emprestimo)
        
        messages.success(request, f'Empréstimo de {cliente.nome} cadastrado com sucesso!')
        return redirect('emprestimo')
    
    clientes = Cliente.objects.filter(usuario=request.user)
    return render(request, 'emprestimo/formulario.html', {'clientes': clientes})


def gerar_parcelas(emprestimo):
    data_vencimento = emprestimo.data_primeiro_vencimento
    for i in range(1, emprestimo.quantidade_parcelas + 1):
        Parcela.objects.create(
            emprestimo=emprestimo,
            numero=i,
            valor=emprestimo.valor_parcela,
            data_vencimento=data_vencimento,
            status='pendente'
        )
        data_vencimento += timedelta(days=30)


@login_required
@verificar_assinatura
def emprestimo_parcelas(request, id):
    emprestimo = get_object_or_404(Emprestimo, id=id, usuario=request.user)
    parcelas = emprestimo.parcelas.all()
    return render(request, 'emprestimo/parcelas.html', {'emprestimo': emprestimo, 'parcelas': parcelas})


@login_required
@verificar_assinatura
def emprestimo_baixar(request, id):
    emprestimo = get_object_or_404(Emprestimo, id=id, usuario=request.user)
    
    if emprestimo.status == 'pago':
        messages.warning(request, 'Este empréstimo já está pago.')
    else:
        emprestimo.status = 'pago'
        emprestimo.save()
        messages.success(request, f'Empréstimo de {emprestimo.cliente.nome} baixado com sucesso!')
    
    return redirect('emprestimo')


# ============================================
# PAGAMENTOS
# ============================================
@login_required
@verificar_assinatura
def pagamento(request):
    usuario = request.user
    hoje = date.today()
    
    # Parcelas pendentes
    parcelas_pendentes = Parcela.objects.filter(
        emprestimo__usuario=usuario,
        status='pendente',
        data_vencimento__gte=hoje
    ).select_related('emprestimo__cliente').order_by('data_vencimento')
    
    pendentes_lista = []
    for p in parcelas_pendentes:
        dias_restantes = (p.data_vencimento - hoje).days
        pendentes_lista.append({
            'id': p.id,
            'cliente_nome': p.emprestimo.cliente.nome,
            'cliente_telefone': p.emprestimo.cliente.telefone,
            'emprestimo_id': p.emprestimo.id,
            'numero': p.numero,
            'total_parcelas': p.emprestimo.quantidade_parcelas,
            'valor': float(p.valor),
            'data_vencimento': p.data_vencimento,
            'dias_restantes': dias_restantes
        })
    
    # Parcelas atrasadas
    parcelas_atrasadas = Parcela.objects.filter(
        emprestimo__usuario=usuario,
        status='pendente',
        data_vencimento__lt=hoje
    ).select_related('emprestimo__cliente').order_by('data_vencimento')
    
    atrasadas_lista = []
    for p in parcelas_atrasadas:
        dias_atraso = (hoje - p.data_vencimento).days
        # ✅ CORREÇÃO: Usar ponto (.) e Decimal
        multa = p.valor * Decimal('0.02')
        juros = p.valor * Decimal('0.00033') * dias_atraso
        valor_total = p.valor + multa + juros
        
        atrasadas_lista.append({
            'id': p.id,
            'cliente_nome': p.emprestimo.cliente.nome,
            'cliente_telefone': p.emprestimo.cliente.telefone,
            'emprestimo_id': p.emprestimo.id,
            'numero': p.numero,
            'total_parcelas': p.emprestimo.quantidade_parcelas,
            'valor_original': float(p.valor),
            'multa': float(multa),
            'juros': float(juros),
            'valor_total': float(valor_total),
            'data_vencimento': p.data_vencimento,
            'dias_atraso': dias_atraso
        })
    
    # Histórico de pagamentos
    historico = Pagamento.objects.filter(
        parcela__emprestimo__usuario=usuario
    ).select_related('parcela__emprestimo__cliente').order_by('-data_pagamento')[:50]
    
    historico_lista = []
    for pag in historico:
        historico_lista.append({
            'id': pag.id,
            'data': pag.data_pagamento,
            'cliente_nome': pag.parcela.emprestimo.cliente.nome,
            'emprestimo_id': pag.parcela.emprestimo.id,
            'parcela_numero': pag.parcela.numero,
            'total_parcelas': pag.parcela.emprestimo.quantidade_parcelas,
            'valor': float(pag.valor),
            'forma_pagamento': pag.forma_pagamento,
            'get_forma_pagamento_display': dict(Pagamento.FORMA_CHOICES).get(pag.forma_pagamento, pag.forma_pagamento),
            'comprovante': pag.comprovante.url if pag.comprovante else None
        })
    
    # Cards de resumo
    inicio_mes = datetime(hoje.year, hoje.month, 1).date()
    recebido_mes = Pagamento.objects.filter(
        parcela__emprestimo__usuario=usuario,
        data_pagamento__date__gte=inicio_mes
    ).aggregate(Sum('valor'))['valor__sum'] or 0
    
    a_receber = parcelas_pendentes.aggregate(Sum('valor'))['valor__sum'] or 0
    
    # ✅ CORREÇÃO: Calcular atraso total com Decimal
    em_atraso_total = Decimal('0')
    for p in parcelas_atrasadas:
        dias = (hoje - p.data_vencimento).days
        multa = p.valor * Decimal('0.02')
        juros = p.valor * Decimal('0.00033') * dias
        em_atraso_total += (p.valor + multa + juros)
    
    context = {
        'recebido_mes': recebido_mes,
        'a_receber': a_receber,
        'em_atraso': float(em_atraso_total),
        'parcelas_pendentes': pendentes_lista,
        'parcelas_atrasadas': atrasadas_lista,
        'historico_pagamentos': historico_lista,
    }
    return render(request, 'pagamentos/lista.html', context)


#==============verificar assinatura=================
@login_required
@verificar_assinatura
def registrar_pagamento(request):
    if request.method == 'POST':
        parcela_id = request.POST.get('parcela_id')
        forma_pagamento = request.POST.get('forma_pagamento')
        valor_pago = request.POST.get('valor')
        comprovante = request.FILES.get('comprovante')
        observacoes = request.POST.get('observacoes', '')
        
        try:
            parcela = Parcela.objects.get(id=parcela_id, emprestimo__usuario=request.user)
            
            if parcela.status == 'pago':
                messages.error(request, 'Esta parcela já foi paga.')
                return redirect('pagamentos')
            
            valor_limpo = valor_pago.replace('.', '').replace(',', '.')
            valor_pago_num = float(valor_limpo)
            
            hoje = date.today()
            if hoje > parcela.data_vencimento:
                dias_atraso = (hoje - parcela.data_vencimento).days
                multa = parcela.valor * 0.02
                juros = parcela.valor * 0.00033 * dias_atraso
                valor_total = parcela.valor + multa + juros
                
                if valor_pago_num < valor_total - 0.01:
                    messages.error(request, f'Valor insuficiente. Total com multa e juros: MT {valor_total:.2f}')
                    return redirect('pagamentos')
            else:
                if valor_pago_num < parcela.valor - 0.01:
                    messages.error(request, f'Valor insuficiente. Valor da parcela: MT {parcela.valor:.2f}')
                    return redirect('pagamentos')
            
            Pagamento.objects.create(
                parcela=parcela,
                valor=valor_pago_num,
                forma_pagamento=forma_pagamento,
                comprovante=comprovante,
                observacoes=observacoes
            )
            
            messages.success(request, f'Pagamento da parcela {parcela.numero} registrado com sucesso!')
        except Parcela.DoesNotExist:
            messages.error(request, 'Parcela não encontrada.')
        except Exception as e:
            messages.error(request, f'Erro ao registrar pagamento: {str(e)}')
        
        return redirect('pagamentos')
    
    return redirect('pagamentos')


@login_required
@verificar_assinatura
def simular_juros(request, parcela_id):
    try:
        parcela = Parcela.objects.get(id=parcela_id, emprestimo__usuario=request.user)
        hoje = date.today()
        
        if parcela.data_vencimento >= hoje:
            return JsonResponse({
                'valor_original': float(parcela.valor),
                'dias_atraso': 0,
                'multa': 0,
                'juros_mora': 0,
                'valor_total': float(parcela.valor)
            })
        
        dias_atraso = (hoje - parcela.data_vencimento).days
        multa = parcela.valor * 0.02
        juros_mora = parcela.valor * 0.00033 * dias_atraso
        valor_total = parcela.valor + multa + juros_mora
        
        return JsonResponse({
            'valor_original': float(parcela.valor),
            'dias_atraso': dias_atraso,
            'multa': float(multa),
            'juros_mora': float(juros_mora),
            'valor_total': float(valor_total)
        })
    except Parcela.DoesNotExist:
        return JsonResponse({'error': 'Parcela não encontrada'}, status=404)


# ============================================
# RELATÓRIOS
# ============================================

@login_required
@verificar_assinatura
def relatorios(request):
    usuario = request.user
    hoje = date.today()
    
    total_clientes = Cliente.objects.filter(usuario=usuario).count()
    total_emprestimos = Emprestimo.objects.filter(usuario=usuario).count()
    valor_total_emprestado = Emprestimo.objects.filter(usuario=usuario).aggregate(Sum('valor'))['valor__sum'] or 0
    
    status_data = Emprestimo.objects.filter(usuario=usuario).values('status').annotate(total=Count('id'))
    status_labels = [dict(Emprestimo.STATUS_CHOICES).get(s['status'], s['status']) for s in status_data]
    status_values = [s['total'] for s in status_data]
    
    top_clientes = Cliente.objects.filter(
        usuario=usuario,
        emprestimos__isnull=False
    ).annotate(
        total_emprestimos=Count('emprestimos'),
        valor_total=Sum('emprestimos__valor')
    ).order_by('-valor_total')[:5]
    
    resumo_status = []
    total_valor = Emprestimo.objects.filter(usuario=usuario).aggregate(Sum('valor'))['valor__sum'] or 0
    for status_code, status_name in Emprestimo.STATUS_CHOICES:
        qs = Emprestimo.objects.filter(usuario=usuario, status=status_code)
        total = qs.count()
        valor = qs.aggregate(Sum('valor'))['valor__sum'] or 0
        percentual = (valor / total_valor * 100) if total_valor > 0 else 0
        resumo_status.append({
            'status': status_code,
            'get_status_display': status_name,
            'total': total,
            'valor': valor,
            'percentual': round(percentual, 1)
        })
    
    monthly_labels = []
    monthly_data = []
    for i in range(5, -1, -1):
        data = hoje - timedelta(days=30*i)
        monthly_labels.append(data.strftime('%b/%Y'))
        total = Emprestimo.objects.filter(
            usuario=usuario,
            data_contrato__year=data.year,
            data_contrato__month=data.month
        ).aggregate(Sum('valor'))['valor__sum'] or 0
        monthly_data.append(float(total))
    
    parcelas_atrasadas = Parcela.objects.filter(
        emprestimo__usuario=usuario,
        status='pendente',
        data_vencimento__lt=hoje
    ).count()
    total_parcelas = Parcela.objects.filter(emprestimo__usuario=usuario).count()
    taxa_inadimplencia = (parcelas_atrasadas / total_parcelas * 100) if total_parcelas > 0 else 0
    
    context = {
        'total_clientes': total_clientes,
        'total_emprestimos': total_emprestimos,
        'valor_total_emprestado': valor_total_emprestado,
        'taxa_inadimplencia': round(taxa_inadimplencia, 1),
        'status_labels': status_labels,
        'status_data': status_values,
        'monthly_labels': monthly_labels,
        'monthly_data': monthly_data,
        'top_clientes': top_clientes,
        'resumo_status': resumo_status,
    }
    
    return render(request, 'relatorio/geral.html', context)