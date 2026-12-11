import { When, Then } from '@badeball/cypress-cucumber-preprocessor'

const Quando = When
const Então = Then


Quando('acesso a tela Unidades Educacionais', function () {
  cy.acessar_unidades_educacionais()
})

Então('o sistema exibe a tela de unidades educacionais', function () {
  cy.validar_tela_unidades_educacionais()
})

Então('o sistema exibe os campos de filtro das unidades educacionais', function () {
  cy.validar_campos_filtro_unidades()
})

Então('o sistema exibe as colunas da listagem de unidades educacionais', function () {
  cy.validar_colunas_listagem_unidades()
})

Então('o sistema exibe o filtro de unidade educacional desabilitado', function () {
  cy.validar_unidade_educacional_desabilitada()
})

Quando('filtro pelo código EOL da unidade educacional', function () {
  cy.filtrar_codigo_eol_unidade()
})

Então('o sistema retorna a unidade educacional pelo código EOL informado', function () {
  cy.validar_filtro_codigo_eol_unidade()
})

Quando('filtro a unidade educacional por {string} com a opção {string}', function (campo, opcao) {
  cy.filtrar_select_unidade(campo, opcao)
})

Então('o sistema retorna as unidades educacionais por {string} com a opção {string}', function (campo, opcao) {
  cy.validar_filtro_select_unidade(campo, opcao)
})

Quando('filtro a unidade educacional pelo lote', function () {
  cy.filtrar_lote_unidade()
})

Então('o sistema retorna as unidades educacionais pelo lote informado', function () {
  cy.validar_filtro_lote_unidade()
})

Quando('filtro dados da unidade educacional inexistente', function () {
  cy.filtrar_unidade_inexistente()
})

Então('o sistema informa que unidade educacional não foi encontrada', function () {
  cy.validar_filtro_unidade_inexistente()
})

Quando('cancelo o filtro de unidade educacional', function () {
  cy.limpar_filtros_unidade()
})

Então('o sistema retorna todas unidades educacionais na listagem', function () {
  cy.validar_filtros_vazios_unidade()
})

Então('o sistema pagina a listagem de unidades educacionais', function () {
  cy.validar_paginacao_unidades()
})
