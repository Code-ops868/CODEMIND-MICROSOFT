/**
 * PAGAMENTOS - LISTA E MODAIS
 * Versão corrigida e otimizada
 */

document.addEventListener('DOMContentLoaded', function() {

    // ============================================
    // REFERÊNCIAS DOS ELEMENTOS
    // ============================================
    const modalPagamentoEl = document.getElementById('modalPagamento');
    const modalSimularEl = document.getElementById('modalSimularJuros');

    let modalPagamento = null;
    let modalSimular = null;

    // Inicializa os modais do Bootstrap 5 apenas se os elementos existirem
    if (modalPagamentoEl) {
        modalPagamento = new bootstrap.Modal(modalPagamentoEl);
    }
    if (modalSimularEl) {
        modalSimular = new bootstrap.Modal(modalSimularEl);
    }

    // ============================================
    // FUNÇÕES AUXILIARES
    // ============================================

    /**
     * Formata número para moeda brasileira (MT)
     */
    function formatarMoeda(valor) {
        return Number(valor).toLocaleString('pt-BR', {
            minimumFractionDigits: 2,
            maximumFractionDigits: 2
        });
    }

    /**
     * Converte string formatada para número
     */
    function parseValor(valor) {
        if (!valor) return 0;
        let cleaned = valor.toString().replace(/\./g, '').replace(',', '.');
        return parseFloat(cleaned) || 0;
    }

    // ============================================
    // FUNÇÕES GLOBAIS (usadas nos botões onclick)
    // ============================================

    window.abrirModalPagamento = function(id, valor, cliente, numero) {
        if (!modalPagamento) return;

        document.getElementById('parcela_id').value = id;
        document.getElementById('cliente_nome').value = cliente || '';
        document.getElementById('parcela_numero').value = numero || '';
        
        const valorInput = document.getElementById('valor_pagamento');
        if (valorInput) {
            valorInput.value = formatarMoeda(valor);
        }

        modalPagamento.show();
    };

    window.abrirModalPagamentoAtrasado = function(id, valorTotal, cliente, numero) {
        if (!modalPagamento) return;

        document.getElementById('parcela_id').value = id;
        document.getElementById('cliente_nome').value = cliente || '';
        document.getElementById('parcela_numero').value = `${numero} (em atraso)`;
        
        const valorInput = document.getElementById('valor_pagamento');
        if (valorInput) {
            valorInput.value = formatarMoeda(valorTotal);
        }

        modalPagamento.show();
    };

    window.simularJuros = function(id) {
        if (!modalSimular) return;

        fetch(`/simular-juros/${id}/`)
            .then(response => {
                if (!response.ok) throw new Error('Erro na resposta do servidor');
                return response.json();
            })
            .then(data => {
                const html = `
                    <div class="text-center mb-3">
                        <i class="bi bi-exclamation-triangle fs-1 text-warning"></i>
                        <h5 class="mt-2">Simulação de Pagamento em Atraso</h5>
                    </div>
                    <div class="bg-dark p-3 rounded mb-3">
                        <div class="row">
                            <div class="col-6">
                                <small class="text-light-70">Valor Original</small>
                                <p class="text-light fw-bold">MT ${formatarMoeda(data.valor_original)}</p>
                            </div>
                            <div class="col-6">
                                <small class="text-light-70">Dias em Atraso</small>
                                <p class="text-danger fw-bold">${data.dias_atraso} dias</p>
                            </div>
                        </div>
                        <hr class="border-secondary">
                        <div class="row">
                            <div class="col-6">
                                <small class="text-light-70">Multa (2%)</small>
                                <p class="text-warning">+ MT ${formatarMoeda(data.multa)}</p>
                            </div>
                            <div class="col-6">
                                <small class="text-light-70">Juros Diários</small>
                                <p class="text-warning">+ MT ${formatarMoeda(data.juros_mora)}</p>
                            </div>
                        </div>
                        <hr class="border-secondary">
                        <div class="text-center">
                            <small class="text-light-70">Total a Pagar</small>
                            <h3 class="text-success">MT ${formatarMoeda(data.valor_total)}</h3>
                        </div>
                    </div>
                    <div class="alert alert-info">
                        <i class="bi bi-info-circle"></i>
                        Juros calculados à taxa de 0,033% ao dia (1% ao mês) + multa fixa de 2%
                    </div>
                `;

                const contentEl = document.getElementById('simulacao-content');
                if (contentEl) contentEl.innerHTML = html;

                modalSimular.show();
            })
            .catch(error => {
                console.error('Erro ao simular juros:', error);
                alert('Não foi possível carregar a simulação de juros. Tente novamente.');
            });
    };

    window.verComprovante = function(url) {
        if (url) {
            window.open(url, '_blank');
        }
    };

    // ============================================
    // FORMATAÇÃO DO CAMPO DE VALOR
    // ============================================
    const valorInput = document.getElementById('valor_pagamento');
    if (valorInput) {
        valorInput.addEventListener('blur', function() {
            let valor = parseValor(this.value);
            if (valor > 0) {
                this.value = formatarMoeda(valor);
            }
        });

        valorInput.addEventListener('focus', function() {
            let valor = parseValor(this.value);
            this.value = valor > 0 ? valor : '';
        });
    }

    // ============================================
    // GARANTE FOCO NOS CAMPOS AO ABRIR O MODAL (CORREÇÃO PRINCIPAL)
    // ============================================
    if (modalPagamentoEl) {
        modalPagamentoEl.addEventListener('shown.bs.modal', function () {
            const primeiroCampoEditavel = modalPagamentoEl.querySelector(
                'input:not([readonly]):not([disabled]), textarea:not([readonly]), select'
            );
            if (primeiroCampoEditavel) {
                setTimeout(() => {
                    primeiroCampoEditavel.focus();
                    primeiroCampoEditavel.select(); // Seleciona o texto para facilitar edição
                }, 300); // Pequeno delay para o modal terminar de abrir
            }
        });
    }

});