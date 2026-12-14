# language: pt

Funcionalidade: Consulta de solicitações de manutenção

  Contexto:
    Dado eu acesso o sistema com a visualização "web"
    E realizo login no sistema Manutenção Escolar com perfil "Admin"

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Solicitações
    Então o sistema exibe a tela de solicitações de manutenção

    Exemplos:
      | caso                             |
      | Tela de solicitações cadastradas |

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Solicitações
    Então o sistema exibe os campos de filtro das solicitações

    Exemplos:
      | caso             |
      | Campos de filtro |

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Solicitações
    Então o sistema exibe as colunas da listagem de solicitações

    Exemplos:
      | caso                |
      | Colunas da listagem |

  Esquema do Cenário: Filtrar por: <caso>
    E acesso a tela Solicitações
    Quando filtro a solicitação por "<campo>" com a opção "<opcao>"
    Então o sistema retorna as solicitações por "<campo>" com a opção "<opcao>"

    Exemplos:
      | caso                | campo            | opcao                      |
      | Solicitante         | solicitante      | UE                         |
      | Fase                | fase             | Solicitação                |
      | Situação            | situacao         | Aguardando análise GME/SME |
      | Tipo de atendimento | tipo_atendimento | Comum                      |

  Esquema do Cenário: Filtrar por: <caso>
    E acesso a tela Solicitações
    Quando filtro a solicitação pela data de envio
    Então o sistema retorna as solicitações pela data de envio

    Exemplos:
      | caso          |
      | Data de envio |

  Esquema do Cenário: Validar: <caso>
    E acesso a tela Solicitações
    Quando cancelo o filtro de solicitação
    Então o sistema retorna todas solicitações na listagem

    Exemplos:
      | caso           |
      | Limpar filtros |

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Solicitações
    Quando clico em visualizar a solicitação
    Então o sistema exibe os detalhes da solicitação

    Exemplos:
      | caso                    |
      | Detalhes da solicitação |

  Esquema do Cenário: Validar: <caso>
    E acesso a tela Solicitações
    Quando filtro dados da solicitação inexistente
    Então o sistema informa que solicitação não foi encontrada

    Exemplos:
      | caso                           |
      | Dados não encontrados na busca |
