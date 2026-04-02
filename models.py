from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from decimal import Decimal


# ============================================
# PLANOS DE ASSINATURA
# ============================================
class Plano(models.Model):
    TIPO_CHOICES = [
        ('mensal', 'Mensal'),
        ('trimestral', 'Trimestral'),
        ('anual', 'Anual'),
    ]
    
    nome = models.CharField('Nome do Plano', max_length=20, choices=TIPO_CHOICES)
    descricao = models.CharField('Descrição', max_length=100, blank=True)
    valor = models.DecimalField('Valor (MT)', max_digits=10, decimal_places=2)
    duracao_dias = models.IntegerField('Duração em Dias')
    periodo_teste = models.BooleanField('Período de Teste', default=False)
    
    def __str__(self):
        return f"{self.get_nome_display()} - {self.valor} MT"
    
    class Meta:
        verbose_name = 'Plano'
        verbose_name_plural = 'Planos'

#===============Mpesa=========================
# Adicionar ao models.py existente

class TransacaoMPESA(models.Model):
    STATUS_CHOICES = [
        ('pendente', 'Pendente'),
        ('processando', 'Processando'),
        ('sucesso', 'Sucesso'),
        ('falhou', 'Falhou'),
        ('cancelado', 'Cancelado'),
    ]
    
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transacoes_mpesa')
    plano = models.ForeignKey(Plano, on_delete=models.SET_NULL, null=True)
    valor = models.DecimalField('Valor (MT)', max_digits=10, decimal_places=2)
    telefone = models.CharField('Telefone M-PESA', max_length=15)
    referencia = models.CharField('Referência', max_length=50, unique=True)
    checkout_request_id = models.CharField('Checkout Request ID', max_length=100, blank=True, null=True)
    merchant_request_id = models.CharField('Merchant Request ID', max_length=100, blank=True, null=True)
    status = models.CharField('Status', max_length=20, choices=STATUS_CHOICES, default='pendente')
    resultado = models.TextField('Resultado', blank=True, null=True)
    data_criacao = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.usuario.username} - {self.valor} MT - {self.status}"
    
    class Meta:
        verbose_name = 'Transação M-PESA'
        verbose_name_plural = 'Transações M-PESA'
        ordering = ['-data_criacao']
# ============================================
# ASSINATURA DO USUÁRIO
# ============================================
class Assinatura(models.Model):
    STATUS_CHOICES = [
        ('ativa', 'Ativa'),
        ('expirada', 'Expirada'),
        ('cancelada', 'Cancelada'),
        ('teste', 'Período de Teste'),
    ]
    
    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name='assinatura')
    plano = models.ForeignKey(Plano, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField('Status', max_length=20, choices=STATUS_CHOICES, default='teste')
    data_inicio = models.DateTimeField(auto_now_add=True)
    data_expiracao = models.DateTimeField()
    data_pagamento = models.DateTimeField(blank=True, null=True)
    
    def __str__(self):
        return f"{self.usuario.username} - {self.get_status_display()}"
    
    def is_active(self):
        from django.utils import timezone
        return self.status == 'ativa' and self.data_expiracao > timezone.now()
    
    class Meta:
        verbose_name = 'Assinatura'
        verbose_name_plural = 'Assinaturas'


# ============================================
# PAGAMENTO DE ASSINATURA
# ============================================
class PagamentoAssinatura(models.Model):
    STATUS_CHOICES = [
        ('pendente', 'Pendente'),
        ('pago', 'Pago'),
        ('falhou', 'Falhou'),
        ('cancelado', 'Cancelado'),
    ]
    
    FORMA_CHOICES = [
        ('dinheiro', 'Dinheiro'),
        ('pix', 'PIX'),
        ('transferencia', 'Transferência'),
        ('cartao', 'Cartão'),
    ]
    
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='pagamentos_assinatura')
    plano = models.ForeignKey(Plano, on_delete=models.SET_NULL, null=True)
    valor = models.DecimalField('Valor (MT)', max_digits=10, decimal_places=2)
    forma_pagamento = models.CharField('Forma de Pagamento', max_length=20, choices=FORMA_CHOICES)
    status = models.CharField('Status', max_length=20, choices=STATUS_CHOICES, default='pendente')
    comprovante = models.FileField('Comprovante', upload_to='comprovantes_assinatura/', blank=True, null=True)
    data_pagamento = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return f"{self.usuario.username} - {self.plano} - {self.valor} MT"
    
    class Meta:
        verbose_name = 'Pagamento de Assinatura'
        verbose_name_plural = 'Pagamentos de Assinatura'
        ordering = ['-data_pagamento']

# ============================================
# 1. PERFIL DO USUÁRIO (estende User)
# ============================================
class PerfilUsuario(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='perfil')
    telefone = models.CharField(
        'Telefone/WhatsApp',
        max_length=20,
        blank=True,
        null=True,
        help_text='Formato: 84 1234567 ou 871234567'
    )
    notificacao_whatsapp = models.BooleanField('Receber notificações via WhatsApp', default=True)
    notificacao_sms = models.BooleanField('Receber notificações via SMS', default=True)
    data_cadastro = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"Perfil de {self.user.get_full_name() or self.user.username}"
    
    class Meta:
        verbose_name = 'Perfil do Usuário'
        verbose_name_plural = 'Perfis dos Usuários'


# ============================================
# 2. CLIENTE (quem pega empréstimo)
# ============================================
class Cliente(models.Model):
    usuario = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='clientes',
        verbose_name='Usuário Responsável'
    )
    nome = models.CharField('Nome Completo', max_length=200)
    email = models.EmailField('E-mail', blank=True, null=True)
    telefone = models.CharField(
        'Telefone/WhatsApp',
        max_length=15,
        help_text='Exemplo: 841234567 ou 851234567'
    )
    endereco = models.TextField('Endereço', blank=True, null=True)
    renda_mensal = models.DecimalField(
        'Renda Mensal (MT)',
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True,
        help_text='Usado para análise de crédito'
    )
    data_nascimento = models.DateField('Data de Nascimento', blank=True, null=True)
    observacoes = models.TextField('Observações', blank=True, null=True)
    data_cadastro = models.DateTimeField(auto_now_add=True)
    data_atualizacao = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return self.nome
    
    class Meta:
        verbose_name = 'Cliente'
        verbose_name_plural = 'Clientes'
        ordering = ['-data_cadastro']
        unique_together = ['usuario', 'telefone']


# ============================================
# 3. EMPRÉSTIMO
# ============================================
class Emprestimo(models.Model):
    STATUS_CHOICES = [
        ('ativo', 'Ativo'),
        ('pago', 'Pago'),
        ('atrasado', 'Atrasado'),
        ('cancelado', 'Cancelado'),
    ]
    
    TIPO_JUROS_CHOICES = [
        ('simples', 'Juros Simples'),
        ('composto', 'Juros Compostos'),
    ]
    
    usuario = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='emprestimos',
        verbose_name='Usuário Responsável'
    )
    cliente = models.ForeignKey(
        Cliente, 
        on_delete=models.CASCADE, 
        related_name='emprestimos',
        verbose_name='Cliente'
    )
    valor = models.DecimalField(
        'Valor do Empréstimo (MT)',
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('100.00'))],
        help_text='Valor mínimo: 100 MT'
    )
    taxa_juros = models.DecimalField(
        'Taxa de Juros (%)',
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(0)],
        help_text='Exemplo: 5.00 = 5%'
    )
    quantidade_parcelas = models.IntegerField(
        'Número de Parcelas',
        validators=[MinValueValidator(1)],
        help_text='Máximo 60 parcelas'
    )
    tipo_juros = models.CharField(
        'Tipo de Juros',
        max_length=10,
        choices=TIPO_JUROS_CHOICES,
        default='composto'
    )
    valor_parcela = models.DecimalField(
        'Valor da Parcela (MT)',
        max_digits=12,
        decimal_places=2,
        blank=True,
        null=True
    )
    data_contrato = models.DateField('Data do Contrato', auto_now_add=True)
    data_primeiro_vencimento = models.DateField('Data do Primeiro Vencimento')
    status = models.CharField('Status', max_length=20, choices=STATUS_CHOICES, default='ativo')
    observacoes = models.TextField('Observações', blank=True, null=True)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)
    
    def save(self, *args, **kwargs):
        # Calcular valor da parcela automaticamente
        if self.valor and self.taxa_juros and self.quantidade_parcelas:
            if self.tipo_juros == 'simples':
                # Juros Simples: J = C * i * t
                total_juros = self.valor * (self.taxa_juros / 100) * self.quantidade_parcelas
                total = self.valor + total_juros
                self.valor_parcela = total / self.quantidade_parcelas
            else:
                # Juros Compostos (PRICE): parcelas fixas
                taxa_mensal = self.taxa_juros / 100
                if taxa_mensal == 0:
                    self.valor_parcela = self.valor / self.quantidade_parcelas
                else:
                    fator = (1 + taxa_mensal) ** self.quantidade_parcelas
                    self.valor_parcela = self.valor * (taxa_mensal * fator) / (fator - 1)
        
        super().save(*args, **kwargs)
    
    def __str__(self):
        return f"{self.cliente.nome} - {self.valor:.2f} MT"
    
    class Meta:
        verbose_name = 'Empréstimo'
        verbose_name_plural = 'Empréstimos'
        ordering = ['-criado_em']


# ============================================
# 4. PARCELA
# ============================================
class Parcela(models.Model):
    STATUS_CHOICES = [
        ('pendente', 'Pendente'),
        ('pago', 'Pago'),
        ('atrasado', 'Atrasado'),
    ]
    
    emprestimo = models.ForeignKey(
        Emprestimo,
        on_delete=models.CASCADE,
        related_name='parcelas',
        verbose_name='Empréstimo'
    )
    numero = models.IntegerField('Número da Parcela')
    valor = models.DecimalField('Valor (MT)', max_digits=12, decimal_places=2)
    data_vencimento = models.DateField('Data de Vencimento')
    data_pagamento = models.DateField('Data de Pagamento', blank=True, null=True)
    status = models.CharField('Status', max_length=20, choices=STATUS_CHOICES, default='pendente')
    
    def __str__(self):
        return f"Parcela {self.numero} - {self.emprestimo.cliente.nome}"
    
    class Meta:
        verbose_name = 'Parcela'
        verbose_name_plural = 'Parcelas'
        ordering = ['data_vencimento']


# ============================================
# 5. PAGAMENTO
# ============================================
class Pagamento(models.Model):
    FORMA_CHOICES = [
        ('dinheiro', 'Dinheiro'),
        ('pix', 'PIX'),
        ('transferencia', 'Transferência Bancária'),
        ('cartao', 'Cartão de Débito/Crédito'),
        ('deposito', 'Depósito Bancário'),
        ('outros', 'Outros'),
    ]
    
    parcela = models.OneToOneField(
        Parcela,
        on_delete=models.CASCADE,
        related_name='pagamento',
        verbose_name='Parcela'
    )
    valor = models.DecimalField('Valor Pago (MT)', max_digits=12, decimal_places=2)
    forma_pagamento = models.CharField('Forma de Pagamento', max_length=20, choices=FORMA_CHOICES)
    data_pagamento = models.DateTimeField('Data do Pagamento', auto_now_add=True)
    comprovante = models.FileField(
        'Comprovante',
        upload_to='comprovantes/%Y/%m/',
        blank=True,
        null=True,
        help_text='JPG, PNG ou PDF (max 5MB)'
    )
    observacoes = models.TextField('Observações', blank=True, null=True)
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Atualizar status da parcela
        self.parcela.status = 'pago'
        self.parcela.data_pagamento = self.data_pagamento.date()
        self.parcela.save()
        
        # Verificar se todas as parcelas do empréstimo estão pagas
        todas_pagas = all(p.status == 'pago' for p in self.parcela.emprestimo.parcelas.all())
        if todas_pagas:
            self.parcela.emprestimo.status = 'pago'
            self.parcela.emprestimo.save()
    
    def __str__(self):
        return f"Pagamento - Parcela {self.parcela.numero} ({self.data_pagamento.strftime('%d/%m/%Y')})"
    
    class Meta:
        verbose_name = 'Pagamento'
        verbose_name_plural = 'Pagamentos'
        ordering = ['-data_pagamento']
