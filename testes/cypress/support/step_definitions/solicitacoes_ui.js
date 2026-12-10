import { When, Then } from '@badeball/cypress-cucumber-preprocessor'

const Quando = When
const Então = Then


Quando('acesso a tela Solicitações', function () {
  cy.acessar_solicitacoes()
})

Então('o sistema exibe a tela de solicitações de manutenção', function () {
  cy.validar_tela_solicitacoes()
})

Então('o sistema exibe os campos de filtro das solicitações', function () {
  cy.validar_campos_filtro_solicitacoes()
})

Então('o sistema exibe as colunas da listagem de solicitações', function () {
  cy.validar_colunas_listagem_solicitacoes()
})

Quando('filtro a solicitação por {string} com a opção {string}', function (campo, opcao) {
  cy.filtrar_select_solicitacao(campo, opcao)
})

Então('o sistema retorna as solicitações por {string} com a opção {string}', function (campo, opcao) {
  cy.validar_filtro_select_solicitacao(campo, opcao)
})

Quando('filtro a solicitação pela data de envio', function () {
  cy.filtrar_data_envio_solicitacao()
})

Então('o sistema retorna as solicitações pela data de envio', function () {
  cy.validar_filtro_data_envio_solicitacao()
})

Quando('filtro dados da solicitação inexistente', function () {
  cy.filtrar_solicitacao_inexistente()
})

Então('o sistema informa que solicitação não foi encontrada', function () {
  cy.validar_filtro_solicitacao_inexistente()
})

Quando('cancelo o filtro de solicitação', function () {
  cy.limpar_filtros_solicitacao()
})

Então('o sistema retorna todas solicitações na listagem', function () {
  cy.validar_filtros_vazios_solicitacao()
})

Quando('clico em visualizar a solicitação', function () {
  cy.visualizar_solicitacao()
})

Então('o sistema exibe os detalhes da solicitação', function () {
  cy.validar_detalhes_solicitacao()
})
