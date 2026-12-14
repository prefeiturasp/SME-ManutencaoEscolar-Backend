class Solicitacoes_Localizadores {

  // menu
  menu_solicitacao = () => 'a[href="/solicitacao_manutencao"]'

  // filtros
  campo_numero_solicitacao = () => '#codigo-solicitacao'
  select_solicitante = () => '#solicitante-solicitacao'
  select_fase = () => '#fase-solicitacao'
  select_situacao = () => '#situacao-solicitacao'
  select_tipo_atendimento = () => '#atendimento-solicitacao'
  select_servico = () => '#servico-solicitacao'
  campo_data_envio = () => '#data-envio-solicitacao'
  valores_selecionados = (idSelect) => `${idSelect}-selecionadas`
  opcoes_select = () => '[data-slot="popover-content"]'
  btn_limpar_filtros = () => 'button:contains("Limpar filtros")'
  btn_buscar_solicitacao = () => 'form button[type="submit"]'

  // listagem
  tbl_linhas = () => 'tbody > tr'
  tbl_codigo = () => 'tbody > tr > :nth-child(1)'
  tbl_tipo_atendimento = () => 'tbody > tr > :nth-child(2)'
  tbl_solicitante = () => 'tbody > tr > :nth-child(3)'
  tbl_data_envio = () => 'tbody > tr > :nth-child(4)'
  tbl_fase = () => 'tbody > tr > :nth-child(5)'
  tbl_situacao = () => 'tbody > tr > :nth-child(6)'
  btn_visualizar_solicitacao = () => 'tbody > tr:first-child a[aria-label^="Detalhes da solicitação"]'
  btn_analisar_solicitacao = () => 'tbody > tr:first-child a[aria-label^="Analisar solicitação"]'

}

export default Solicitacoes_Localizadores
