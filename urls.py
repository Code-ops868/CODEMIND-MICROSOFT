from django.urls import path
from . import views

urlpatterns = [
    #Login
    path('', views.inicio, name='inicio'),
    path('login/', views.login_view, name='login'),
    path('cadastro/', views.cadastro_view, name='cadastro'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Clientes
    path('clientes/', views.lista_clientes, name='clientes'),
    path('clientes/novo/', views.cliente_cadastrar, name='cliente_cadastrar'),
    path('clientes/editar/<int:id>/', views.cliente_editar, name='cliente_editar'),
    path('clientes/excluir/<int:id>/', views.cliente_excluir, name='cliente_excluir'),
    
    # Empréstimos
    path('emprestimo/', views.lista_emprestimos, name='emprestimo'),
    path('emprestimo/novo/', views.emprestimo_cadastrar, name='emprestimo_cadastrar'),
    path('emprestimo/parcelas/<int:id>/', views.emprestimo_parcelas, name='emprestimo_parcelas'),
    path('emprestimo/baixar/<int:id>/', views.emprestimo_baixar, name='emprestimo_baixar'),
    
    # Pagamentos
    path('pagamento/', views.pagamento, name='pagamento'),
    path('registrar-pagamento/', views.registrar_pagamento, name='registrar_pagamento'),
    path('simular-juros/<int:parcela_id>/', views.simular_juros, name='simular_juros'),
    
    # Planos pagamento via mpesa
    path('planos/', views.planos, name='planos'),  # ← ESTA LINHA DEVE EXISTIR
    path('pagamento-plano/<str:plano_nome>/', views.pagamento_plano, name='pagamento_plano'),
    path('confirmar-pagamento/<int:pagamento_id>/', views.confirmar_pagamento, name='confirmar_pagamento'),
    
    #Confirmacao de pagamentos
    path('mpesa/pagamento/<str:plano_nome>/', views.pagamento_mpesa, name='pagamento_mpesa'),
    path('mpesa/status/<int:transacao_id>/', views.pagamento_mpesa_status, name='pagamento_mpesa_status'),
    path('mpesa/callback/', views.mpesa_callback, name='mpesa_callback'),
    # Relatórios
    path('relatorios/', views.relatorios, name='relatorios'),
    
    # ❌ REMOVA ESTA LINHA SE EXISTIR:
    # re_path(r'^(?P<path>.*)$', serve, ...)  ← ISSO ESTÁ CAUSANDO O PROBLEMA
]