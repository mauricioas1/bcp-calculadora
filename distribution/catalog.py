"""Catálogo versionado de responsabilidades técnicas e especialidades.

Pesos = calibração inicial fundamentada (SPECS/distribuicao-bcp-especialidades/SPEC.md, D1). Qualquer mudança de
peso deve incrementar CATALOG_VERSION: o resultado registra a versão usada, para rastreabilidade.
"""

CATALOG_VERSION = "2026.11-1"
DIMENSIONS = ("business_rules", "interface_elements", "boundaries")
VALID_POINTS = (1, 2, 3, 5, 8)

# Força da evidência (D2): presença, não contagem.
STRENGTH = {"fato": 1.0, "indicio": 0.5}

# id → dimensão, rótulo, peso Back-end (Front-end = 1 − peso), fundamento.
RESPONSIBILITIES = {
    "regra.decisao": ("business_rules", "Decisão condicional / regra de negócio", 0.75,
                      "Regra garantida no servidor; a tela reflete o estado (habilita, oculta, avisa)."),
    "regra.fluxo": ("business_rules", "Fluxo com etapas / aprovação", 0.60,
                    "Estado do processo persistido no servidor; jornada por etapas na tela."),
    "regra.validacao": ("business_rules", "Cálculo ou validação", 0.50,
                        "Validação nos dois lados: segurança no servidor, retorno imediato na tela."),
    "regra.excecao": ("business_rules", "Tratamento de erro ou exceção", 0.60,
                      "Erro tratado no servidor; mensagem e estado de erro na tela."),
    "regra.alternativo": ("business_rules", "Fluxo alternativo", 0.50,
                          "Desvio decidido no servidor e conduzido na jornada."),
    "ui.campo": ("interface_elements", "Campos de entrada", 0.20,
                 "Componente na tela; o dado é recebido e persistido pelo servidor."),
    "ui.acao": ("interface_elements", "Botões e ações", 0.10,
                "Ação na tela que dispara uma operação no servidor."),
    "ui.lista": ("interface_elements", "Listas, tabelas e cards", 0.35,
                 "Exibição na tela; consulta, filtro e paginação no servidor."),
    "ui.mensagem": ("interface_elements", "Mensagens de erro ou sucesso", 0.10,
                    "Exibição na tela; o conteúdo pode vir do servidor."),
    "ui.tela_nova": ("interface_elements", "Tela ou contexto novo", 0.15,
                     "Rota e composição na tela; carga de dados no servidor."),
    "ui.dinamico": ("interface_elements", "Comportamento dinâmico", 0.25,
                    "Interação na tela; tempo real pode exigir envio ou consulta no servidor."),
    "ui.outro": ("interface_elements", "Outros componentes (gráfico, menu, aba, modal)", 0.15,
                 "Predominantemente visual."),
    "int.remoto": ("boundaries", "Serviço remoto ou sistema externo", 0.90,
                   "Chamada feita pelo servidor; a tela exibe estados de carregamento."),
    "int.pontual": ("boundaries", "Troca pontual (consulta, transação, pagamento)", 0.80,
                    "Resposta síncrona; estados de espera e erro na tela."),
    "int.assincrono": ("boundaries", "Mensageria ou webhook", 1.00,
                       "Processamento assíncrono exclusivamente no servidor."),
    "int.dispositivo": ("boundaries", "Dispositivo físico", 0.30,
                        "Acesso ao recurso a partir do cliente."),
}

# Regra da camada ausente (D3).
CLIENT_EVIDENCE = frozenset({"ui.campo", "ui.acao", "ui.lista", "ui.mensagem", "ui.tela_nova", "ui.dinamico",
                             "ui.outro", "int.dispositivo"})
SERVER_EVIDENCE = frozenset({"regra.decisao", "regra.fluxo", "regra.excecao", "int.remoto", "int.pontual",
                             "int.assincrono"})

# Especialidades por camada (D-evolução). Plataformas do cliente compartilham os mesmos BCP de cliente.
SPECIALTIES = (
    {"id": "backend", "label": "Back-end", "layer": "servidor", "platforms": []},
    {"id": "frontend", "label": "Front-end", "layer": "cliente", "platforms": ["web"]},
)
FUTURE_PLATFORMS = ("android", "ios")      # cliente: não duplicam BCP
CROSS_CUTTING = ("qa", "devops")            # esforço transversal: fora da distribuição de complexidade


def dimension_of(responsibility_id):
    return RESPONSIBILITIES[responsibility_id][0]


def label_of(responsibility_id):
    return RESPONSIBILITIES[responsibility_id][1]


def backend_weight(responsibility_id):
    return RESPONSIBILITIES[responsibility_id][2]


def rationale_of(responsibility_id):
    return RESPONSIBILITIES[responsibility_id][3]
