import Solicitacoes_Localizadores from '../locators/solicitacoes_locators'

const solicitacoes_localizadores = new Solicitacoes_Localizadores()

Cypress.Commands.add('acessar_solicitacoes', () => {
  // Espera o menu montar após o login. Se não montar, a mensagem de falha traz a URL
  // e o início do texto visível para indicar em que tela a sessão ficou.
  cy.get('body', { timeout: 60000 }).should(($body) => {
    const visivel = $body.find('main, nav, form').text().replace(/\s+/g, ' ').slice(0, 300)
    expect(
      $body.find(solicitacoes_localizadores.menu_solicitacao()).length,
      `menu Solicitação não encontrado | url=${window.location.href} | tela=${visivel}`
    ).to.be.greaterThan(0)
  })

  cy.get(solicitacoes_localizadores.menu_solicitacao())
    .should('be.visible')
    .click()

  cy.url({ timeout: 30000 }).should('include', 'solicitacao_manutencao')

  // Aguarda a tela e a listagem terminarem de carregar: o formulário é remontado
  // quando a listagem chega, e interagir antes disso detacha os elementos do DOM
  cy.contains('Solicitações de manutenção', { timeout: 30000 })
    .should('be.visible')

  // A listagem termina de carregar com linhas ou com a mensagem de lista vazia
  cy.get('body', { timeout: 60000 }).should(($body) => {
    const comLinhas = $body.find(solicitacoes_localizadores.tbl_linhas()).length > 0
    const vazio = $body.text().includes('Não encontramos dados para esta busca')
    expect(comLinhas || vazio, 'listagem carregada').to.be.true
  })

  cy.get(solicitacoes_localizadores.btn_buscar_solicitacao(), { timeout: 30000 })
    .should('be.visible')
})

Cypress.Commands.add('buscar_solicitacao', () => {
  // O botão é recriado quando a listagem recarrega; localiza de novo a cada tentativa
  cy.get(solicitacoes_localizadores.btn_buscar_solicitacao(), { timeout: 30000 })
    .should('be.visible')
    .and('not.be.disabled')

  cy.get(solicitacoes_localizadores.btn_buscar_solicitacao()).then(($btn) => {
    cy.wrap($btn.get(0)).click({ force: true })
  })

  // Resultado da busca: ou a tabela com linhas, ou a mensagem de lista vazia.
  // O aria-busy não serve aqui, pois o contêiner some quando a lista vem vazia.
  cy.get('body', { timeout: 30000 }).should(($body) => {
    const comLinhas = $body.find(solicitacoes_localizadores.tbl_linhas()).length > 0
    const vazio = $body.text().includes('Não encontramos dados para esta busca')
    expect(comLinhas || vazio, 'listagem atualizada após a busca').to.be.true
  })
})

Cypress.Commands.add('digitar_numero_solicitacao', (valor) => {
  // O campo é remontado quando a listagem termina de carregar; repete a digitação
  // até o valor permanecer no campo, em vez de falhar com o elemento detachado
  const digitar = (tentativas) => {
    cy.get(solicitacoes_localizadores.campo_numero_solicitacao(), { timeout: 30000 })
      .should('be.visible')
      .then(($campo) => {
        cy.wrap($campo.get(0)).clear({ force: true }).type(valor, { force: true })
      })

    cy.get('body').then(($body) => {
      const atual = $body.find(solicitacoes_localizadores.campo_numero_solicitacao()).val()
      if (atual !== valor && tentativas > 0) {
        digitar(tentativas - 1)
      }
    })
  }

  digitar(3)

  cy.get(solicitacoes_localizadores.campo_numero_solicitacao())
    .should('have.value', valor)
})

Cypress.Commands.add('validar_tela_solicitacoes', () => {
  cy.contains('Solicitações de manutenção')
    .should('be.visible')

  cy.contains('Refine sua busca')
    .should('be.visible')

  cy.contains('Solicitações cadastradas')
    .should('be.visible')
})

Cypress.Commands.add('validar_campos_filtro_solicitacoes', () => {
  cy.contains('Número da solicitação').should('be.visible')
  cy.contains('Solicitante').should('be.visible')
  cy.contains('Fase').should('be.visible')
  cy.contains('Situação').should('be.visible')
  cy.contains('Tipo de atendimento').should('be.visible')
  cy.contains('Serviço').should('be.visible')
  cy.contains('Data de envio').should('be.visible')

  cy.get(solicitacoes_localizadores.btn_limpar_filtros())
    .should('be.visible')

  cy.get(solicitacoes_localizadores.btn_buscar_solicitacao())
    .should('be.visible')
})

Cypress.Commands.add('validar_colunas_listagem_solicitacoes', () => {
  cy.contains('th', 'Código da solicitação').should('be.visible')
  cy.contains('th', 'Tipo de atendimento').should('be.visible')
  cy.contains('th', 'Solicitante').should('be.visible')
  cy.contains('th', 'Data de envio').should('be.visible')
  cy.contains('th', 'Fase').should('be.visible')
  cy.contains('th', 'Situação').should('be.visible')

  cy.get(solicitacoes_localizadores.tbl_linhas())
    .should('have.length.greaterThan', 0)
})

Cypress.Commands.add('abrir_filtro_solicitacao', (seletor) => {
  // O gatilho do filtro é recriado quando a listagem termina de carregar. Localiza o
  // elemento de novo a cada tentativa e só segue quando o popover abrir de fato.
  const abrir = (tentativas) => {
    cy.get(seletor, { timeout: 30000 }).should('be.visible')

    cy.get('body').then(($body) => {
      const gatilho = $body.find(seletor).get(0)
      if (gatilho) {
        gatilho.click()
      }
    })

    cy.get('body').then(($body) => {
      const aberto = $body.find(seletor).attr('aria-expanded') === 'true'
      if (!aberto && tentativas > 0) {
        abrir(tentativas - 1)
      }
    })
  }

  abrir(4)

  cy.get(seletor).should('have.attr', 'aria-expanded', 'true')
})

Cypress.Commands.add('filtrar_select_solicitacao', (campo, opcao) => {
  const selects = {
    solicitante: solicitacoes_localizadores.select_solicitante(),
    fase: solicitacoes_localizadores.select_fase(),
    situacao: solicitacoes_localizadores.select_situacao(),
    tipo_atendimento: solicitacoes_localizadores.select_tipo_atendimento(),
    servico: solicitacoes_localizadores.select_servico(),
  }

  if (!selects[campo]) {
    throw new Error(`Campo não configurado: ${campo}`)
  }

  cy.abrir_filtro_solicitacao(selects[campo])

  cy.get(solicitacoes_localizadores.opcoes_select(), { timeout: 15000 })
    .should('be.visible')
    .contains(opcao)
    .click()

  // Fecha o popover da multiseleção e só segue quando ele estiver realmente fechado,
  // pois com o popover aberto o restante da página fica inerte
  cy.get(selects[campo]).type('{esc}', { force: true })
  cy.get(selects[campo]).should('have.attr', 'aria-expanded', 'false')

  cy.buscar_solicitacao()
})

Cypress.Commands.add('validar_filtro_select_solicitacao', (campo, opcao) => {
  const colunas = {
    solicitante: solicitacoes_localizadores.tbl_solicitante(),
    fase: solicitacoes_localizadores.tbl_fase(),
    situacao: solicitacoes_localizadores.tbl_situacao(),
    tipo_atendimento: solicitacoes_localizadores.tbl_tipo_atendimento(),
  }

  cy.get(solicitacoes_localizadores.tbl_linhas())
    .should('have.length.greaterThan', 0)

  // O filtro por serviço não possui coluna própria na listagem.
  // O should com callback repete até a tabela refletir o filtro aplicado.
  if (colunas[campo]) {
    cy.get(colunas[campo]).should(($celulas) => {
      expect($celulas.length, 'linhas na listagem').to.be.greaterThan(0)
      $celulas.each((_, celula) => {
        expect(celula.textContent.trim()).to.equal(opcao)
      })
    })
  }
})

Cypress.Commands.add('filtrar_data_envio_solicitacao', () => {
  cy.get(solicitacoes_localizadores.campo_data_envio())
    .should('be.visible')
    .click()

  // Intervalo do mês corrente: do dia 1 ao dia 28, presentes em todos os meses
  cy.get('[role="dialog"] [role="gridcell"]:not([data-outside="true"]) button, [role="dialog"] td:not([data-outside="true"]) button')
    .contains(/^1$/)
    .click()

  cy.get('[role="dialog"] [role="gridcell"]:not([data-outside="true"]) button, [role="dialog"] td:not([data-outside="true"]) button')
    .contains(/^28$/)
    .click()

  cy.get(solicitacoes_localizadores.campo_data_envio()).type('{esc}', { force: true })
  cy.get(solicitacoes_localizadores.campo_data_envio())
    .should('have.attr', 'aria-expanded', 'false')

  cy.buscar_solicitacao()
})

Cypress.Commands.add('validar_filtro_data_envio_solicitacao', () => {
  cy.contains('Solicitações cadastradas')
    .should('be.visible')

  cy.get(solicitacoes_localizadores.campo_data_envio())
    .should('not.contain', '00/00/0000')
})

Cypress.Commands.add('filtrar_solicitacao_inexistente', () => {
  cy.digitar_numero_solicitacao('9999999')

  cy.buscar_solicitacao()
})

Cypress.Commands.add('validar_filtro_solicitacao_inexistente', () => {
  cy.contains('Não encontramos dados para esta busca')
    .should('be.visible')
})

Cypress.Commands.add('limpar_filtros_solicitacao', () => {
  cy.digitar_numero_solicitacao('9999999')

  cy.buscar_solicitacao()

  cy.contains('Não encontramos dados para esta busca')
    .should('be.visible')

  cy.get(solicitacoes_localizadores.btn_limpar_filtros())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_filtros_vazios_solicitacao', () => {
  cy.get(solicitacoes_localizadores.campo_numero_solicitacao())
    .should('be.visible')
    .and('have.value', '')

  cy.contains('Não encontramos dados para esta busca')
    .should('not.exist')

  cy.get(solicitacoes_localizadores.tbl_linhas(), { timeout: 30000 })
    .should('have.length.greaterThan', 0)
})

Cypress.Commands.add('visualizar_solicitacao', () => {
  // Aguarda a listagem carregar antes de clicar, pois a tabela re-renderiza
  cy.get(solicitacoes_localizadores.tbl_linhas(), { timeout: 30000 })
    .should('have.length.greaterThan', 0)

  cy.get(solicitacoes_localizadores.btn_visualizar_solicitacao())
    .should('be.visible')
    .click({ force: true })
})

Cypress.Commands.add('validar_detalhes_solicitacao', () => {
  cy.url({ timeout: 10000 }).should('match', /solicitacao_manutencao\/visualizar\/.+/)
})
