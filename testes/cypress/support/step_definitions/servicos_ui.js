import { When, Then } from '@badeball/cypress-cucumber-preprocessor'

const Quando = When
const Então = Then


Quando('acesso a tela Serviços', function () {
  cy.acessar_servicos() 
})

Quando('removo serviço de teste remanescente', function () {
  cy.remover_servico_teste_remanescente()
})

Quando('existe um serviço de teste cadastrado', function () {
  cy.garantir_servico_teste_existente()
})

Quando('existe um serviço descartável cadastrado', function () {
  cy.criar_servico_descartavel()
})

Quando('crio cadastro de serviço com nome único {string}', function () {
  cy.criar_servico_unico()
})

Então('o sistema salva o serviço e removo o serviço criado', function () {
  cy.validar_cadastro_servico()
  cy.remover_servico_cadastrado()
})

Quando('crio cadastro de serviço {string}', function () {
  cy.criar_servico()   
})

Então('o sistema salva o serviço', function () { 
  cy.validar_cadastro_servico()
})

Quando('não preencho o cadastro de serviço {string}', function () {
  cy.clicar_cadastrar_servico() 
})

Então('o sistema não cadastra o serviço sem campos obrigatórios', function () { 
  cy.validar_campos_preenchidos_servico()
})

Quando('cancelo preenchimento o cadastro de serviço {string}', function () {
  cy.clicar_cancelar_cadastro_servico() 
})

Então('o sistema não cadastra o serviço retornando para listagem', function () { 
  cy.validar_cancelar_cadastro_servico()
})

Então('o sistema informa serviço já cadastrado', function () { 
  cy.validar_cadastro_servico_duplicado()
})

Quando('cancelo a exclusão do cadastro de serviço {string}', function () {
  cy.cancelar_exclusao_servico()
})

Então('o sistema não exclui o serviço retornando para os detalhes', function () { 
  cy.validar_editar_servico()
})

Quando('aciono a exclusão do cadastro de serviço {string}', function () {
})

Quando('fecho o modal de exclusão do serviço', function () {
  cy.acionar_exclusao_servico()
})

Quando('clico para excluir o cadastro de serviço {string}', function () {
  cy.excluir_servico()
})

Então('o sistema exclui o serviço', function () { 
  cy.validar_exclusao_servico()
})

Quando('edito o cadastro de serviço {string}', function () {
  cy.editar_servico()   
})

Então('o sistema salva a edição do serviço', function () { 
  cy.validar_edicao_servico() 
})

Quando('apago o preenchimento no cadastro de serviço {string}', function () {
  cy.editar_campos_servico()  
})

Então('o sistema campos obrigatórios salva a edição do serviço', function () {
  cy.validar_campos_obrigatorios_servico() 
})

Quando('cancelo edição do cadastro de serviço {string}', function () {
  cy.cancelar_edicao_servico()   
})

Então('o sistema não edita o serviço retornando para listagem', function () {
  cy.validar_cancelar_cadastro_servico() 
})

Quando('insiro os mesmos dados do serviço {string}', function () { 
  cy.editar_servico_existente()
})

Então('o sistema informa serviço ao tentar salvar o serviço', function () {
  cy.validar_cadastro_servico_duplicado() 
})

Quando('filtro o nome do serviço {string}', function () {
  cy.filtrar_nome_servico()  
})

Então('o sistema retorna o serviço', function () {
  cy.validar_filtro_nome_servico()  
})

Quando('filtro o status do serviço {string}', function () {
  cy.filtrar_status_servico()  
})

Então('o sistema retorna o serviço ativo', function () {
  cy.validar_filtro_status_servico()  
})

Quando('cancelo o filtro de serviço {string}', function () {
  cy.limpar_filtro_servico()  
})

Então('o sistema retorna todos serviços na listagem', function () {
  cy.validar_filtro_vazio_servico() 
})

Quando('clico no cadastro de serviço {string}', function () {
  cy.consultar_detalhes_servico()  
})

Então('o sistema exibe os detalhes do serviço', function () {
  cy.validar_editar_servico()  
})

Quando('filtro dados do serviço inexistente', function () {
  cy.filtrar_servico_inexistente()  
})

Então('o sistema informa que serviço não foi encontrado', function () {
  cy.validar_filtro_servico_inexistente()  
})