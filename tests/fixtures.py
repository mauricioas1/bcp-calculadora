"""Histórias de referência usadas nos testes."""

STORIES = {
    "sem_evidencia": "Como usuário quero alterar o texto do rodapé do site para o novo endereço da empresa.",
    "checkout_pix": (
        "Como cliente, quero um checkout onde escolho o frete, aplico cupom com validação de validade e pago via PIX "
        "integrado ao banco. Se o cupom estiver vencido, exibir mensagem de erro."
    ),
    "impressora": (
        "Como operador, quero imprimir a etiqueta na impressora térmica ao finalizar o pedido, com o código de barras "
        "do produto."
    ),
    "credito_completo": (
        "Como gerente, quero uma nova tela de aprovação de crédito:\n"
        "1. O analista envia a proposta\n"
        "2. Se o valor for acima do limite, encaminhar para o diretor\n"
        "3. Caso o cliente tenha restrição no Serasa, rejeitar\n"
        "4. Quando aprovado, integrar com o SAP e notificar o cliente\n"
        "A tela deve ter filtros, tabela com paginação, gráfico de status em tempo real e botões de aprovar/reprovar."
    ),
    "multi_sistemas": "Quando aprovado, consultar o Serasa, integrar com o SAP e pagar via PIX, registrando o status no CRM.",
    "so_interface": "Como analista, quero uma nova página de relatório com um campo de data, um botão de exportar e uma tabela.",
    "acentuado": (
        "Ao salvar o cadastro, a aplicação valida o CPF. Se a condição não for válida, exibir alerta. "
        "Caso contrário, gravar no banco de dados."
    ),
    "sincronizacao": "Sincronizar diariamente o catálogo de produtos com o ERP por meio de uma API.",
}
