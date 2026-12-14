import Unidades_Educacionais_Localizadores from '../locators/unidades_educacionais_locators'

const unidades_localizadores = new Unidades_Educacionais_Localizadores()

Cypress.Commands.add('acessar_unidades_educacionais', () => {
  cy.get(unidades_localizadores.menu_cadastro(), { timeout: 60000 })
    .should('be.visible')
    .click()

  cy.get(unidades_localizadores.opcao_unidades_educacionais())
    .should('be.visible')
    .click()

  cy.url({ timeout: 30000 }).should('include', 'unidades-educacionais')

  cy.contains('Unidades Educacionais cadastradas', { timeout: 60000 })
    .should('be.visible')

  cy.get(unidades_localizadores.tbl_linhas(), { timeout: 60000 })
    .should('have.length.greaterThan', 0)

  cy.get(unidades_localizadores.btn_buscar_unidade(), { timeout: 30000 })
    .should('be.visible')
})

Cypress.Commands.add('buscar_unidade_educacional', () => {
  cy.get(unidades_localizadores.btn_buscar_unidade(), { timeout: 30000 })
    .should('be.visible')
    .and('not.be.disabled')

  cy.get(unidades_localizadores.btn_buscar_unidade()).then(($btn) => {
    cy.wrap($btn.get(0)).click({ force: true })
  })

  cy.get('body', { timeout: 30000 }).should(($body) => {
    const comLinhas = $body.find(unidades_localizadores.tbl_linhas()).length > 0
    const vazio = $body.text().includes('Não encontramos dados para esta busca')
    expect(comLinhas || vazio, 'listagem atualizada após a busca').to.be.true
  })
})

Cypress.Commands.add('digitar_filtro_unidade', (seletor, valor) => {
  const digitar = (tentativas) => {
    cy.get(seletor, { timeout: 30000 })
      .should('be.visible')
      .then(($campo) => {
        cy.wrap($campo.get(0)).clear({ force: true }).type(valor, { force: true })
      })

    cy.get('body').then(($body) => {
      const atual = $body.find(seletor).val()
      if (atual !== valor && tentativas > 0) {
        digitar(tentativas - 1)
      }
    })
  }

  digitar(3)

  cy.get(seletor).should('have.value', valor)
})

Cypress.Commands.add('abrir_filtro_unidade', (seletor) => {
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

Cypress.Commands.add('selecionar_filtro_unidade', (seletor, opcao) => {
  cy.abrir_filtro_unidade(seletor)

  const opcaoExata = new RegExp(`^\\s*${opcao.replace(/[.*+?^${}()|[\]\\/]/g, '\\$&')}\\s*$`)

  cy.get(unidades_localizadores.opcoes_select(), { timeout: 15000 })
    .should('be.visible')
    .contains('[cmdk-item], [role="option"]', opcaoExata)
    .click()

  cy.get(seletor).type('{esc}', { force: true })
  cy.get(seletor).should('have.attr', 'aria-expanded', 'false')
})

Cypress.Commands.add('validar_tela_unidades_educacionais', () => {
  cy.contains('Unidade Educacional')
    .should('be.visible')

  cy.contains('Refine sua busca')
    .should('be.visible')

  cy.contains('Unidades Educacionais cadastradas')
    .should('be.visible')
})

Cypress.Commands.add('validar_campos_filtro_unidades', () => {
  cy.contains('label', 'CODESC (Código EOL)').should('be.visible')
  cy.contains('label', 'Tipo de escola').should('be.visible')
  cy.contains('label', 'Diretoria Regional de Educação (DRE)').should('be.visible')
  cy.contains('label', 'Subprefeitura').should('be.visible')
  cy.contains('label', 'Unidade Educacional').should('be.visible')
  cy.contains('label', 'Lote').should('be.visible')
  cy.contains('label', 'Status').should('be.visible')

  cy.get(unidades_localizadores.btn_limpar_filtros())
    .should('be.visible')

  cy.get(unidades_localizadores.btn_buscar_unidade())
    .should('be.visible')
})

Cypress.Commands.add('validar_colunas_listagem_unidades', () => {
  cy.contains('th', 'CODESC (Código EOL)').should('be.visible')
  cy.contains('th', 'Tipo de escola').should('be.visible')
  cy.contains('th', 'Unidade Educacional').should('be.visible')
  cy.contains('th', 'Diretoria Regional (DRE)').should('be.visible')
  cy.contains('th', 'Subprefeitura').should('be.visible')
  cy.contains('th', 'Lote').should('be.visible')
  cy.contains('th', 'Status').should('be.visible')

  cy.get(unidades_localizadores.tbl_linhas())
    .should('have.length.greaterThan', 0)
})

Cypress.Commands.add('validar_unidade_educacional_desabilitada', () => {
  cy.get(unidades_localizadores.select_unidade_educacional())
    .should('be.visible')
    .and('be.disabled')
})

Cypress.Commands.add('filtrar_codigo_eol_unidade', () => {
  cy.get(unidades_localizadores.tbl_codigo_eol(), { timeout: 30000 })
    .first()
    .invoke('text')
    .then((codigo) => {
      const codigoEol = codigo.trim()
      Cypress.env('CODIGO_EOL_FILTRADO', codigoEol)

      cy.digitar_filtro_unidade(unidades_localizadores.campo_codigo_eol(), codigoEol)
    })

  cy.buscar_unidade_educacional()
})

Cypress.Commands.add('validar_filtro_codigo_eol_unidade', () => {
  const codigoEol = Cypress.env('CODIGO_EOL_FILTRADO')

  cy.get(unidades_localizadores.tbl_codigo_eol()).should(($celulas) => {
    expect($celulas.length, 'linhas na listagem').to.equal(1)
    expect($celulas.first().text().trim()).to.equal(codigoEol)
  })
})

Cypress.Commands.add('filtrar_select_unidade', (campo, opcao) => {
  const selects = {
    tipo_escola: unidades_localizadores.select_tipo_escola(),
    dre: unidades_localizadores.select_dre(),
    subprefeitura: unidades_localizadores.select_subprefeitura(),
    status: unidades_localizadores.select_status(),
  }

  if (!selects[campo]) {
    throw new Error(`Campo não configurado: ${campo}`)
  }

  cy.selecionar_filtro_unidade(selects[campo], opcao)

  cy.buscar_unidade_educacional()
})

Cypress.Commands.add('validar_filtro_select_unidade', (campo, opcao) => {
  const colunas = {
    tipo_escola: unidades_localizadores.tbl_tipo_escola(),
    dre: unidades_localizadores.tbl_dre(),
    subprefeitura: unidades_localizadores.tbl_subprefeitura(),
    status: unidades_localizadores.tbl_status(),
  }

  cy.get(colunas[campo]).should(($celulas) => {
    expect($celulas.length, 'linhas na listagem').to.be.greaterThan(0)
    $celulas.each((_, celula) => {
      expect(celula.textContent.trim()).to.equal(opcao)
    })
  })
})

Cypress.Commands.add('filtrar_lote_unidade', () => {
  cy.get(unidades_localizadores.tbl_lote(), { timeout: 30000 })
    .filter((_, celula) => celula.textContent.trim() !== '')
    .first()
    .invoke('text')
    .then((lote) => {
      const loteFiltrado = lote.trim()
      Cypress.env('LOTE_FILTRADO', loteFiltrado)

      cy.digitar_filtro_unidade(unidades_localizadores.campo_lote(), loteFiltrado)
    })

  cy.buscar_unidade_educacional()
})

Cypress.Commands.add('validar_filtro_lote_unidade', () => {
  const loteFiltrado = Cypress.env('LOTE_FILTRADO')

  cy.get(unidades_localizadores.tbl_lote()).should(($celulas) => {
    expect($celulas.length, 'linhas na listagem').to.be.greaterThan(0)
    $celulas.each((_, celula) => {
      expect(celula.textContent.trim()).to.equal(loteFiltrado)
    })
  })
})

Cypress.Commands.add('filtrar_unidade_inexistente', () => {
  cy.digitar_filtro_unidade(unidades_localizadores.campo_codigo_eol(), '9999999')

  cy.buscar_unidade_educacional()
})

Cypress.Commands.add('validar_filtro_unidade_inexistente', () => {
  cy.contains('Não encontramos dados para esta busca')
    .should('be.visible')
})

Cypress.Commands.add('limpar_filtros_unidade', () => {
  cy.digitar_filtro_unidade(unidades_localizadores.campo_codigo_eol(), '9999999')

  cy.buscar_unidade_educacional()

  cy.contains('Não encontramos dados para esta busca')
    .should('be.visible')

  cy.get(unidades_localizadores.btn_limpar_filtros())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_filtros_vazios_unidade', () => {
  cy.get(unidades_localizadores.campo_codigo_eol())
    .should('be.visible')
    .and('have.value', '')

  cy.contains('Não encontramos dados para esta busca')
    .should('not.exist')

  cy.get(unidades_localizadores.tbl_linhas(), { timeout: 30000 })
    .should('have.length.greaterThan', 0)
})

Cypress.Commands.add('validar_paginacao_unidades', () => {
  cy.get(unidades_localizadores.rodape_registros())
    .should('contain', 'Mostrando 1-10 de')

  cy.get(unidades_localizadores.btn_pagina_anterior())
    .should('be.disabled')

  cy.get(unidades_localizadores.btn_pagina_2())
    .should('be.visible')
    .click()

  cy.get(unidades_localizadores.rodape_registros())
    .should('contain', 'Mostrando 11-20 de')

  cy.get(unidades_localizadores.btn_pagina_atual())
    .should('have.text', '2')
})
