# language: pt

Funcionalidade: Consulta de unidades educacionais

  Contexto:
    Dado eu acesso o sistema com a visualização "web"
    E realizo login no sistema Manutenção Escolar com perfil "Admin"

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Unidades Educacionais
    Então o sistema exibe a tela de unidades educacionais

    Exemplos:
      | caso                                |
      | Tela de unidades educacionais       |

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Unidades Educacionais
    Então o sistema exibe os campos de filtro das unidades educacionais

    Exemplos:
      | caso             |
      | Campos de filtro |

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Unidades Educacionais
    Então o sistema exibe as colunas da listagem de unidades educacionais

    Exemplos:
      | caso                |
      | Colunas da listagem |

  Esquema do Cenário: Exibir: <caso>
    E acesso a tela Unidades Educacionais
    Então o sistema exibe o filtro de unidade educacional desabilitado

    Exemplos:
      | caso                                           |
      | Filtro de unidade educacional sem DRE selecionada |

  Esquema do Cenário: Filtrar por: <caso>
    E acesso a tela Unidades Educacionais
    Quando filtro pelo código EOL da unidade educacional
    Então o sistema retorna a unidade educacional pelo código EOL informado

    Exemplos:
      | caso       |
      | Código EOL |

  Esquema do Cenário: Filtrar por: <caso>
    E acesso a tela Unidades Educacionais
    Quando filtro a unidade educacional por "<campo>" com a opção "<opcao>"
    Então o sistema retorna as unidades educacionais por "<campo>" com a opção "<opcao>"

    Exemplos:
      | caso           | campo         | opcao        |
      | Tipo de escola | tipo_escola   | CCI/CIPS     |
      | DRE            | dre           | DRE IPIRANGA |
      | Subprefeitura  | subprefeitura | SE           |
      | Status         | status        | Ativo        |

  Esquema do Cenário: Filtrar por: <caso>
    E acesso a tela Unidades Educacionais
    Quando filtro a unidade educacional pelo lote
    Então o sistema retorna as unidades educacionais pelo lote informado

    Exemplos:
      | caso |
      | Lote |

  Esquema do Cenário: Validar: <caso>
    E acesso a tela Unidades Educacionais
    Quando cancelo o filtro de unidade educacional
    Então o sistema retorna todas unidades educacionais na listagem

    Exemplos:
      | caso           |
      | Limpar filtros |

  Esquema do Cenário: Validar: <caso>
    E acesso a tela Unidades Educacionais
    Então o sistema pagina a listagem de unidades educacionais

    Exemplos:
      | caso      |
      | Paginação |

  Esquema do Cenário: Validar: <caso>
    E acesso a tela Unidades Educacionais
    Quando filtro dados da unidade educacional inexistente
    Então o sistema informa que unidade educacional não foi encontrada

    Exemplos:
      | caso                           |
      | Dados não encontrados na busca |
