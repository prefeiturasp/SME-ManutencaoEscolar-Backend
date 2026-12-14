class Unidades_Educacionais_Localizadores {

  menu_cadastro = () => 'button[aria-controls="submenu-cadastro"]'
  opcao_unidades_educacionais = () => '#submenu-cadastro a[href="/unidades-educacionais"]'

  campo_codigo_eol = () => '#codigo_eol'
  select_tipo_escola = () => '#tipo_escola'
  select_dre = () => '#diretoria_regional'
  select_subprefeitura = () => '#subprefeitura'
  select_unidade_educacional = () => '#unidade_educacional'
  campo_lote = () => '#lote'
  select_status = () => '#status'
  opcoes_select = () => '[data-slot="popover-content"]'
  btn_limpar_filtros = () => 'button:contains("Limpar filtros")'
  btn_buscar_unidade = () => 'button:contains("Buscar Unidade Educacional")'

  tbl_linhas = () => 'tbody > tr'
  tbl_codigo_eol = () => 'tbody > tr > :nth-child(1)'
  tbl_tipo_escola = () => 'tbody > tr > :nth-child(2)'
  tbl_unidade = () => 'tbody > tr > :nth-child(3)'
  tbl_dre = () => 'tbody > tr > :nth-child(4)'
  tbl_subprefeitura = () => 'tbody > tr > :nth-child(5)'
  tbl_lote = () => 'tbody > tr > :nth-child(6)'
  tbl_status = () => 'tbody > tr > :nth-child(7)'
  btn_editar_unidade = () => 'tbody > tr:first-child button[aria-label^="Editar"]'

  rodape_registros = () => 'span:contains("Mostrando")'
  btn_pagina_2 = () => 'button[aria-label="Ir para a página 2"]'
  btn_pagina_atual = () => 'button[aria-current="page"]'
  btn_pagina_anterior = () => 'button[aria-label="Página anterior"]'
  btn_proxima_pagina = () => 'button[aria-label="Próxima página"]'

}

export default Unidades_Educacionais_Localizadores
