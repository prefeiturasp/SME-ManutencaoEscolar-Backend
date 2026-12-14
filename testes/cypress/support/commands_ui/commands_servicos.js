import Servicos_Localizadores from '../locators/servicos_locators'

const servicos_localizadores = new Servicos_Localizadores()

Cypress.Commands.add('acessar_servicos', () => { 
  cy.get(servicos_localizadores.menu_cadastro())
    .should('exist')
    .click()

  cy.get(servicos_localizadores.menu_servicos())
    .should('be.visible')
    .click()

  cy.url({ timeout: 10000 }).should('include', 'servicos')
})

// "Teste automação" é um dado permanente do ambiente, usado por consulta, edição
// e duplicidade. No QA ele possui vínculo com ordem de serviço, então o sistema
// bloqueia a exclusão ("Não é possível excluir o serviço"). Por isso nenhum teste
// o exclui: operações destrutivas usam serviços descartáveis com nome único.
const SERVICO_TESTE = 'Teste automação'
const MSG_LISTAGEM_VAZIA = 'Não encontramos dados para esta busca'

const nome_unico = (prefixo) => `${prefixo} ${Date.now()}`

// Busca um serviço pelo nome e aguarda o resultado da busca atual, descartando
// a listagem anterior: só considera carregado quando há o botão do serviço
// buscado ou a mensagem de listagem vazia. Retorna se o serviço foi encontrado.
const buscar_servico = (nome) => {
  const btn_editar = servicos_localizadores.btn_editar_servico_por_nome(nome)

  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .and('not.be.disabled')
    .clear()
    .type(nome)
    .should('have.value', nome)

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get('body', { timeout: 30000 }).should(($body) => {
    const existe = $body.find(btn_editar).length > 0
    const vazio = $body.text().includes(MSG_LISTAGEM_VAZIA)
    expect(existe || vazio, 'resultado da busca carregado').to.be.true
  })

  return cy.get('body').then(($body) => $body.find(btn_editar).length > 0)
}

const buscar_servico_teste = () => buscar_servico(SERVICO_TESTE)

// Cadastra um serviço pela UI e aguarda a confirmação.
const cadastrar_servico = (nome) => {
  cy.get(servicos_localizadores.btn_cadastrar_servicos())
    .should('be.visible')
    .click()

  cy.url({ timeout: 30000 }).should('include', '/servicos/cadastrar')

  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type(nome)
    .should('have.value', nome)

  cy.get(servicos_localizadores.select_status())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.opcoes_status())
    .should('be.visible')
    .contains('Ativo')
    .click()

  cy.get(servicos_localizadores.btn_salvar_cadastro())
    .should('be.visible')
    .click()

  cy.contains('O serviço foi cadastrado.', { timeout: 30000 })
    .should('be.visible')

  // O toast aparece antes de a página voltar para a listagem. Aguarda a saída
  // de /cadastrar para que o próximo passo não encontre o filtro desabilitado.
  cy.url({ timeout: 30000 }).should('not.include', '/cadastrar')
}

// Abre a edição do serviço a partir da listagem já filtrada.
const abrir_edicao_servico = (nome) => {
  cy.get(servicos_localizadores.btn_editar_servico_por_nome(nome), { timeout: 30000 })
    .should('be.visible')
    .first()
    .click()

  cy.url({ timeout: 30000 }).should('include', '/editar')
}

// Exclui o serviço aberto na tela de edição e confirma a exclusão.
const excluir_servico_aberto = () => {
  cy.get(servicos_localizadores.btn_excluir_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_confirmar_exclusao())
    .should('be.visible')
    .click()
}

// Garante que EXISTE o serviço permanente "Teste automação", cadastrando-o se
// necessário. Nunca o exclui.
Cypress.Commands.add('garantir_servico_teste_existente', () => {
  buscar_servico_teste().then((existe) => {
    if (!existe) {
      cadastrar_servico(SERVICO_TESTE)
    }
  })
})

// Cadastra um serviço descartável com nome único para o teste de exclusão.
// Como é novo, não possui vínculo com ordem de serviço e pode ser excluído.
Cypress.Commands.add('criar_servico_descartavel', () => {
  const nome = nome_unico('Teste exclusao')
  cy.wrap(nome).as('nome_servico_descartavel')
  cadastrar_servico(nome)
})

// Cadastro com sucesso: usa nome único para não colidir com o serviço
// permanente "Teste automação" e não deixar resíduo (excluído ao final).
Cypress.Commands.add('criar_servico_unico', () => {
  const nome = nome_unico('Teste cadastro')
  cy.wrap(nome).as('nome_servico_cadastrado')

  cy.get(servicos_localizadores.btn_cadastrar_servicos())
    .should('be.visible')
    .click()

  cy.url({ timeout: 30000 })
    .should('include', '/servicos/cadastrar')

  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type(nome)
    .should('have.value', nome)

  cy.get(servicos_localizadores.select_status())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.opcoes_status())
    .should('be.visible')
    .contains('Ativo')
    .click()

  cy.get(servicos_localizadores.btn_salvar_cadastro())
    .should('be.visible')
    .click()
})

// Remove o serviço criado no cadastro com sucesso. Por ser novo não tem
// vínculo com ordem de serviço, então a exclusão é permitida.
Cypress.Commands.add('remover_servico_cadastrado', () => {
  cy.get('@nome_servico_cadastrado').then((nome) => {
    cy.url({ timeout: 30000 }).should('not.include', '/cadastrar')
    buscar_servico(nome)
    abrir_edicao_servico(nome)
    excluir_servico_aberto()
    cy.contains('O serviço foi excluído.', { timeout: 30000 })
      .should('be.visible')
  })
})

Cypress.Commands.add('criar_servico', () => {
  cy.get(servicos_localizadores.btn_cadastrar_servicos())
    .should('be.visible')
    .click()

  cy.url({ timeout: 30000 })
    .should('include', '/servicos/cadastrar')

  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.select_status())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.opcoes_status())
    .should('be.visible')
    .contains('Ativo')
    .click()

  cy.get(servicos_localizadores.btn_salvar_cadastro())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_cadastro_servico', () => {
  cy.contains('O serviço foi cadastrado.', { timeout: 30000 })
    .should('be.visible')

  // O toast aparece antes de a página voltar para a listagem. Aguarda a saída
  // de /cadastrar para que o próximo passo não encontre o filtro desabilitado.
  cy.url({ timeout: 30000 }).should('not.include', '/cadastrar')
})

Cypress.Commands.add('clicar_cadastrar_servico', () => {  
  cy.get(servicos_localizadores.btn_cadastrar_servicos())
    .should('be.visible')
    .click() 
})

Cypress.Commands.add('validar_campos_preenchidos_servico', () => {
  cy.get(servicos_localizadores.btn_salvar_cadastro())
    .should('not.exist')
})

Cypress.Commands.add('clicar_cancelar_cadastro_servico', () => {
  cy.get(servicos_localizadores.btn_cadastrar_servicos())
    .should('be.visible')
    .click() 
     
  cy.get(servicos_localizadores.btn_cancelar())
    .should('be.visible')
    .click() 
})

Cypress.Commands.add('validar_cancelar_cadastro_servico', () => {
  cy.get(servicos_localizadores.btn_cadastrar_servicos())
    .should('be.visible')
})

Cypress.Commands.add('validar_cadastro_servico_duplicado', () => {
  cy.contains('Já existe um serviço com este nome cadastrado no sistema.')
})

Cypress.Commands.add('cancelar_exclusao_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_editar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_excluir_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_cancelar_exclusao())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_editar_servico', () => {
  cy.url({ timeout: 10000 }).should('include', '/editar')
})

Cypress.Commands.add('acionar_exclusao_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_editar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_excluir_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_cancelar_exclusao())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('excluir_servico', () => {
  cy.get('@nome_servico_descartavel').then((nome) => {
    buscar_servico(nome)
    abrir_edicao_servico(nome)
    excluir_servico_aberto()
  })
})

Cypress.Commands.add('validar_exclusao_servico', () => {
  cy.contains('O serviço foi excluído.', { timeout: 30000 })
    .should('be.visible')

  cy.url({ timeout: 30000 }).should('not.include', '/editar')
})

Cypress.Commands.add('editar_servico', () => {
  buscar_servico_teste()
  abrir_edicao_servico(SERVICO_TESTE)

  // O serviço permanente mantém o status da execução anterior. Escolher sempre o
  // mesmo status não altera o formulário e o botão salvar não fica disponível,
  // então alterna para o status oposto ao atual.
  cy.get(servicos_localizadores.select_status(), { timeout: 30000 })
    .should('be.visible')
    .invoke('text')
    .then((statusAtual) => {
      const novoStatus = statusAtual.includes('Inativo') ? 'Ativo' : 'Inativo'

      cy.get(servicos_localizadores.select_status())
        .click()

      cy.get(servicos_localizadores.opcoes_status())
        .should('be.visible')
        .contains(new RegExp(`^${novoStatus}$`))
        .click()
    })

  cy.get(servicos_localizadores.btn_salvar_cadastro(), { timeout: 30000 })
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_edicao_servico', () => {
  cy.contains('As alterações foram salvas.', { timeout: 30000 })
    .should('be.visible')
})

Cypress.Commands.add('cancelar_edicao_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_editar_servico())
    .should('be.visible')
    .click()

  cy.url().should('include', '/servicos/').and('include', '/editar')

  cy.get(servicos_localizadores.btn_cancelar())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('editar_servico_existente', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_editar_servico())
    .should('be.visible') 
    .click()

  cy.url().should('include', '/servicos/').and('include', '/editar')

  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .clear()
	
	cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste serviço')

  cy.get(servicos_localizadores.btn_salvar_cadastro())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('editar_campos_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_editar_servico())
    .should('be.visible')
    .click()

  cy.url().should('include', '/servicos/').and('include', '/editar')

  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .clear()

  cy.get(servicos_localizadores.select_status())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_campos_obrigatorios_servico', () => {
  cy.contains('Campo obrigatório')  
})

Cypress.Commands.add('filtrar_nome_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_filtro_nome_servico', () => {
  cy.get(servicos_localizadores.tbl_nome())
    .should('contain', 'Teste automação')  
})

Cypress.Commands.add('filtrar_status_servico', () => {
  cy.get(servicos_localizadores.select_status())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.opcoes_status())
    .should('be.visible')
    .contains('Ativo')
    .click()

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_filtro_status_servico', () => {
  cy.get(servicos_localizadores.tbl_status())
    .should('contain', 'Ativo')  
})

Cypress.Commands.add('filtrar_servico_inexistente', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Serviço inexistente')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_filtro_servico_inexistente', () => {
  cy.contains('Não encontramos dados para esta busca')
})

Cypress.Commands.add('limpar_filtro_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Serviço inexistente')

  cy.get(servicos_localizadores.btn_limpar_filtro())
    .should('be.visible')
    .click()
})

Cypress.Commands.add('validar_filtro_vazio_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .should('have.value', '')
})

Cypress.Commands.add('consultar_detalhes_servico', () => {
  cy.get(servicos_localizadores.campo_nome())
    .should('be.visible')
    .type('Teste automação')

  cy.get(servicos_localizadores.btn_buscar_servico())
    .should('be.visible')
    .click()

  cy.get(servicos_localizadores.btn_editar_servico())
    .should('be.visible')
    .click()
})