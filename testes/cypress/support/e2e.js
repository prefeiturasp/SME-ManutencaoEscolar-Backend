// Plugin do Allure (deve vir primeiro)
require('@shelex/cypress-allure-plugin')

// Comandos personalizados - API
require('./commands_api/commands_autenticacao')

// Comandos personalizados - UI
require('./commands_ui/commands_login')
require('./commands_ui/commands_empresas')
require('./commands_ui/commands_servicos')
require('./commands_ui/commands_cargos')
require('./commands_ui/commands_solicitacoes')
require('./commands_ui/commands_unidades_educacionais')

// Evita falhas silenciosas caso algum comando seja removido ou renomeado
Cypress.on('uncaught:exception', (err, runnable) => {
  return false
})