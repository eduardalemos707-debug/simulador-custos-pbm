from datetime import datetime
import matplotlib.pyplot as plt
import streamlit as st

st.set_page_config(
    page_title="Simulador de Custos PBM | Consultoria",
    page_icon="❄️",
    layout="wide",
)

PADRAO_FIXOS = {
    "capacidade_freezer_litros": 76.0,
    "consumo_freezer_kwh_mes": 22.0,
    "tarifa_energia_kwh": 0.7758,
    "manutencao_mensal_rs": 120.0,
    "depreciacao_mensal_rs": 7.33,
    "folha_equipe_rs": 3536.0,
    "jornada_mensal_horas": 176.0,
}

PADRAO_ITEM = {
    "nome_item": "Ozivy (1,34 mg/mL) - PBM",
    "preco_liquido_pbm": 332.96,
    "cmv_unitario": 200.04,
    "embalagem_unitaria": 15.20,
    "entradas_mes": 15,
    "vendas_mes": 6,
    "estoque_final": 9,
    "qtd_media_cubagem": 7.0,
    "volume_item_litros": 0.53,
    "tempo_atendimento_min": 10.0,
    "tempo_recebimento_min": 25.0,
}


def fmt_brl(valor: float) -> str:
    sinal = "-" if valor < 0 else ""
    absoluto = abs(valor)
    inteiro, centavos = f"{absoluto:,.2f}".split(".")
    inteiro_br = inteiro.replace(",", ".")
    return f"{sinal}R$ {inteiro_br},{centavos}"


def fmt_pct(valor: float, decimais: int = 1) -> str:
    return f"{valor:.{decimais}f}".replace(".", ",") + "%"


def fmt_un(valor: float | None, decimais: int = 1) -> str:
    if valor is None:
        return "N/A (MC unit. ≤ 0)"
    return f"{valor:.{decimais}f}".replace(".", ",") + " un."


def restaurar_padroes():
    for chave, val in PADRAO_FIXOS.items():
        st.session_state[f"fixo_{chave}"] = val
    for chave, val in PADRAO_ITEM.items():
        st.session_state[f"item_{chave}"] = val


def inicializar_estado():
    for chave, val in PADRAO_FIXOS.items():
        st.session_state.setdefault(f"fixo_{chave}", val)
    for chave, val in PADRAO_ITEM.items():
        st.session_state.setdefault(f"item_{chave}", val)


def calcular_custeio(fixos: dict, item: dict) -> dict:
    percentual_cubagem = (
        (item["qtd_media_cubagem"] * item["volume_item_litros"])
        / fixos["capacidade_freezer_litros"]
        if fixos["capacidade_freezer_litros"] > 0
        else 0.0
    )
    energia_equipamento_rs = fixos["consumo_freezer_kwh_mes"] * fixos["tarifa_energia_kwh"]
    energia_rateada_rs = energia_equipamento_rs * percentual_cubagem
    manutencao_rateada_rs = fixos["manutencao_mensal_rs"] * percentual_cubagem
    depreciacao_rateada_rs = fixos["depreciacao_mensal_rs"] * percentual_cubagem
    custo_refrigeracao = energia_rateada_rs + manutencao_rateada_rs + depreciacao_rateada_rs

    custo_hora_equipe = (
        fixos["folha_equipe_rs"] / fixos["jornada_mensal_horas"]
        if fixos["jornada_mensal_horas"] > 0
        else 0.0
    )
    horas_atendimento = (item["vendas_mes"] * item["tempo_atendimento_min"]) / 60.0
    horas_recebimento = (item["entradas_mes"] * item["tempo_recebimento_min"]) / 60.0
    horas_totais = horas_atendimento + horas_recebimento
    mao_de_obra_rateada_rs = horas_totais * custo_hora_equipe

    custos_fixos_apropriados = custo_refrigeracao + mao_de_obra_rateada_rs
    custos_fixos_sem_depreciacao = custos_fixos_apropriados - depreciacao_rateada_rs

    receita_liquida = item["vendas_mes"] * item["preco_liquido_pbm"]
    cmv_total = item["vendas_mes"] * item["cmv_unitario"]
    embalagem_total = item["vendas_mes"] * item["embalagem_unitaria"]
    custos_variaveis_totais = cmv_total + embalagem_total
    custo_variavel_unitario = item["cmv_unitario"] + item["embalagem_unitaria"]

    margem_contribuicao = receita_liquida - custos_variaveis_totais
    margem_unitaria = (
        margem_contribuicao / item["vendas_mes"]
        if item["vendas_mes"] > 0
        else (item["preco_liquido_pbm"] - custo_variavel_unitario)
    )
    margem_pct = (
        (margem_contribuicao / receita_liquida) * 100.0
        if receita_liquida > 0
        else (
            ((item["preco_liquido_pbm"] - custo_variavel_unitario) / item["preco_liquido_pbm"]) * 100.0
            if item["preco_liquido_pbm"] > 0
            else 0.0
        )
    )

    resultado_variavel = margem_contribuicao - custos_fixos_apropriados

    base_rateio_absorcao = (
        item["entradas_mes"] if item["entradas_mes"] > 0 else max(item["vendas_mes"], 1)
    )
    custo_fixo_unit_absorcao = custos_fixos_apropriados / base_rateio_absorcao
    custos_fixos_absorvidos_vendas = custo_fixo_unit_absorcao * item["vendas_mes"]
    custos_fixos_estoque_final = custo_fixo_unit_absorcao * item["estoque_final"]
    resultado_absorcao = margem_contribuicao - custos_fixos_absorvidos_vendas

    # Análise CVL / Ponto de Equilíbrio (Ref. Aula 14)
    pe_quantidade = (
        custos_fixos_apropriados / margem_unitaria if margem_unitaria > 0 else None
    )
    pe_valor = (
        custos_fixos_apropriados / (margem_pct / 100.0) if margem_pct > 0 else None
    )
    pe_sem_depreciacao_un = (
        max(0.0, custos_fixos_sem_depreciacao) / margem_unitaria
        if margem_unitaria > 0
        else None
    )
    margem_seguranca_un = (
        item["vendas_mes"] - pe_quantidade if pe_quantidade is not None else None
    )

    return {
        "percentual_cubagem": percentual_cubagem,
        "energia_rateada_rs": energia_rateada_rs,
        "manutencao_rateada_rs": manutencao_rateada_rs,
        "depreciacao_rateada_rs": depreciacao_rateada_rs,
        "custo_refrigeracao": custo_refrigeracao,
        "custo_hora_equipe": custo_hora_equipe,
        "horas_totais": horas_totais,
        "mao_de_obra_rateada_rs": mao_de_obra_rateada_rs,
        "custos_fixos_apropriados": custos_fixos_apropriados,
        "custos_fixos_sem_depreciacao": custos_fixos_sem_depreciacao,
        "receita_liquida": receita_liquida,
        "cmv_total": cmv_total,
        "embalagem_total": embalagem_total,
        "custos_variaveis_totais": custos_variaveis_totais,
        "custo_variavel_unitario": custo_variavel_unitario,
        "margem_contribuicao": margem_contribuicao,
        "margem_unitaria": margem_unitaria,
        "margem_pct": margem_pct,
        "resultado_variavel": resultado_variavel,
        "custos_fixos_estoque_final": custos_fixos_estoque_final,
        "resultado_absorcao": resultado_absorcao,
        "pe_quantidade": pe_quantidade,
        "pe_valor": pe_valor,
        "pe_sem_depreciacao_un": pe_sem_depreciacao_un,
        "margem_seguranca_un": margem_seguranca_un,
    }


def exibir_diagnostico(res: dict):
    if res["resultado_variavel"] < 0 and res["margem_contribuicao"] > 0:
        st.warning(
            f"**Atenção:** O item gera margem de **{fmt_brl(res['margem_unitaria'])}/un.**, mas os custos fixos "
            f"apropriados (**{fmt_brl(res['custos_fixos_apropriados'])}**, com mão de obra de "
            f"**{fmt_brl(res['mao_de_obra_rateada_rs'])}**) superam a margem total no período."
        )
    elif res["resultado_variavel"] < 0:
        st.error(
            "**Alerta:** Resultado negativo no período. Vale revisar o volume de vendas, "
            "o repasse do PBM ou o tempo operacional."
        )
    else:
        st.success(
            "**Operação viável no período:** A margem de contribuição cobre os custos fixos "
            "apropriados e deixa resultado positivo."
        )


def exibir_graficos(item: dict, res: dict):
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.2))
    fig.suptitle(f"Análise Visual — {item['nome_item']}", fontsize=11, fontweight="bold")

    categorias = ["CMV", "Embalagem", "Mão de Obra", "Frigobar"]
    valores = [
        res["cmv_total"],
        res["embalagem_total"],
        res["mao_de_obra_rateada_rs"],
        res["custo_refrigeracao"],
    ]
    max_v1 = max(valores) if valores else 1.0
    barras1 = ax1.bar(categorias, valores, color=["#4C72B0", "#55A868", "#DD8452", "#8172B3"])
    ax1.set_title("Composição dos Custos e Gastos (R$)")
    ax1.set_ylabel("R$")
    ax1.set_ylim(0, max_v1 * 1.18 if max_v1 > 0 else 10)
    ax1.grid(axis="y", linestyle="--", alpha=0.4)
    for b in barras1:
        h = b.get_height()
        ax1.text(
            b.get_x() + b.get_width() / 2,
            h + (max_v1 * 0.02),
            fmt_brl(h),
            ha="center",
            va="bottom",
            fontsize=8,
        )

    labels_2 = ["Custeio\nVariável", "Custeio por\nAbsorção", "Fixo no\nEstoque Final"]
    valores_2 = [
        res["resultado_variavel"],
        res["resultado_absorcao"],
        res["custos_fixos_estoque_final"],
    ]
    min_v2 = min(valores_2 + [0.0])
    max_v2 = max(valores_2 + [0.0])
    amp_v2 = max(max_v2 - min_v2, 1.0)
    barras2 = ax2.bar(labels_2, valores_2, color=["#2A9D8F", "#264653", "#E9C46A"])
    ax2.axhline(0, color="black", linewidth=0.8)
    ax2.set_title("Resultados e Custo no Estoque (R$)")
    ax2.set_ylabel("R$")
    ax2.set_ylim(min_v2 - amp_v2 * 0.16, max_v2 + amp_v2 * 0.16)
    ax2.grid(axis="y", linestyle="--", alpha=0.4)
    for b in barras2:
        h = b.get_height()
        if h >= 0:
            ax2.text(
                b.get_x() + b.get_width() / 2,
                h + (amp_v2 * 0.02),
                fmt_brl(h),
                ha="center",
                va="bottom",
                fontsize=8,
            )
        else:
            ax2.text(
                b.get_x() + b.get_width() / 2,
                h - (amp_v2 * 0.02),
                fmt_brl(h),
                ha="center",
                va="top",
                fontsize=8,
            )

    plt.tight_layout()
    st.pyplot(fig)
    plt.close(fig)


def gerar_relatorio_txt(fixos: dict, item: dict, res: dict) -> str:
    agora = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"""DIAGNÓSTICO DE CUSTOS — MEDICAMENTOS TERMOLÁBEIS (PBM)
Gerado em: {agora}
Item: {item['nome_item']}

1. RESULTADOS DO PERÍODO
- Receita Líquida: {fmt_brl(res['receita_liquida'])}
- Custos Variáveis Totais (CMV + Embalagem): {fmt_brl(res['custos_variaveis_totais'])}
- Margem de Contribuição Total: {fmt_brl(res['margem_contribuicao'])} ({fmt_pct(res['margem_pct'])})
- Margem de Contribuição Unitária: {fmt_brl(res['margem_unitaria'])}
- Custos Fixos Apropriados: {fmt_brl(res['custos_fixos_apropriados'])}
  * Refrigeração ({fmt_pct(res['percentual_cubagem'] * 100, 2)} cubagem): {fmt_brl(res['custo_refrigeracao'])}
  * Mão de Obra ({res['horas_totais']:.2f}h a {fmt_brl(res['custo_hora_equipe'])}/h): {fmt_brl(res['mao_de_obra_rateada_rs'])}
- Resultado (Custeio Variável): {fmt_brl(res['resultado_variavel'])}
- Resultado (Custeio por Absorção): {fmt_brl(res['resultado_absorcao'])}
- Custos Fixos no Estoque Final ({item['estoque_final']} un.): {fmt_brl(res['custos_fixos_estoque_final'])}

2. ANÁLISE CVL / PONTO DE EQUILÍBRIO
- Ponto de Equilíbrio em Quantidade: {fmt_un(res['pe_quantidade'])}
- Ponto de Equilíbrio em Valor: {fmt_brl(res['pe_valor']) if res['pe_valor'] is not None else 'N/A'}
- Ponto de Equilíbrio sem Depreciação: {fmt_un(res['pe_sem_depreciacao_un'])}
- Margem de Segurança Operacional (Vendas - PE): {fmt_un(res['margem_seguranca_un'])}
"""


inicializar_estado()

st.title("Diagnóstico de Custos • Medicamentos Termolábeis (PBM)")
st.caption("Ferramenta de apoio gerencial com Custeio Variável/Absorção, Ponto de Equilíbrio (CVL) e Análise de Cenários.")

with st.sidebar:
    st.header("Parâmetros Fixos da Loja")
    st.caption("Frigobar, manutenção rotineira e base da equipe.")
    fixos = {
        "capacidade_freezer_litros": st.number_input("Capacidade do frigobar (L)", min_value=1.0, key="fixo_capacidade_freezer_litros", step=1.0),
        "consumo_freezer_kwh_mes": st.number_input("Consumo do frigobar (kWh/mês)", min_value=0.0, key="fixo_consumo_freezer_kwh_mes", step=1.0),
        "tarifa_energia_kwh": st.number_input("Tarifa de energia (R$/kWh)", min_value=0.0, key="fixo_tarifa_energia_kwh", step=0.01, format="%.4f"),
        "manutencao_mensal_rs": st.number_input("Manutenção rotineira (R$/mês)", min_value=0.0, key="fixo_manutencao_mensal_rs", step=5.0),
        "depreciacao_mensal_rs": st.number_input("Depreciação mensal (R$/mês)", min_value=0.0, key="fixo_depreciacao_mensal_rs", step=0.5),
        "folha_equipe_rs": st.number_input("Folha mensal da equipe (R$)", min_value=0.0, key="fixo_folha_equipe_rs", step=50.0),
        "jornada_mensal_horas": st.number_input("Jornada mensal por pessoa (h)", min_value=1.0, key="fixo_jornada_mensal_horas", step=4.0),
    }
    st.divider()
    st.button("Restaurar valores padrão", on_click=restaurar_padroes, use_container_width=True)

aba1, aba2, aba3 = st.tabs(["Simulador & Diagnóstico", "Análise de Cenários (CVL)", "Guia Rápido"])

with aba1:
    col_e1, col_e2, col_e3 = st.columns(3)
    with col_e1:
        nome_item = st.text_input("Medicamento / Simulação", key="item_nome_item")
        preco_liquido_pbm = st.number_input("Preço líquido PBM (R$/un.)", min_value=0.0, key="item_preco_liquido_pbm", step=1.0)
        cmv_unitario = st.number_input("CMV unitário (R$/un.)", min_value=0.0, key="item_cmv_unitario", step=1.0)
        embalagem_unitaria = st.number_input("Embalagem térmica (R$/un.)", min_value=0.0, key="item_embalagem_unitaria", step=0.5)
    with col_e2:
        entradas_mes = st.number_input("Entradas no mês (un.)", min_value=0, key="item_entradas_mes", step=1)
        vendas_mes = st.number_input("Vendas no mês (un.)", min_value=0, key="item_vendas_mes", step=1)
        estoque_final = st.number_input("Estoque final (un.)", min_value=0, key="item_estoque_final", step=1)
        calcular_est_auto = st.checkbox("Calcular estoque final automaticamente (Entradas - Vendas)", value=False)
        if calcular_est_auto:
            estoque_final = max(0, int(entradas_mes) - int(vendas_mes))
            st.caption(f"Estoque final calculado: **{estoque_final} un.**")
        elif int(estoque_final) != max(0, int(entradas_mes) - int(vendas_mes)):
            st.caption(
                f"ℹ️ Estoque informado ({estoque_final} un.) difere de Entradas - Vendas "
                f"({max(0, int(entradas_mes) - int(vendas_mes))} un.) — ex.: estoque inicial ou perda."
            )
    with col_e3:
        qtd_media_cubagem = st.number_input("Qtd. média p/ cubagem (un.)", min_value=0.0, key="item_qtd_media_cubagem", step=0.5)
        volume_item_litros = st.number_input("Volume por unidade (L)", min_value=0.0, key="item_volume_item_litros", step=0.01)
        tempo_atendimento_min = st.number_input("Atendimento por venda (min)", min_value=0.0, key="item_tempo_atendimento_min", step=1.0)
        tempo_recebimento_min = st.number_input("Recebimento por entrada (min)", min_value=0.0, key="item_tempo_recebimento_min", step=1.0)

    item_atual = {
        "nome_item": nome_item,
        "preco_liquido_pbm": preco_liquido_pbm,
        "cmv_unitario": cmv_unitario,
        "embalagem_unitaria": embalagem_unitaria,
        "entradas_mes": entradas_mes,
        "vendas_mes": vendas_mes,
        "estoque_final": estoque_final,
        "qtd_media_cubagem": qtd_media_cubagem,
        "volume_item_litros": volume_item_litros,
        "tempo_atendimento_min": tempo_atendimento_min,
        "tempo_recebimento_min": tempo_recebimento_min,
    }

    res = calcular_custeio(fixos, item_atual)
    st.divider()

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Receita Líquida", fmt_brl(res["receita_liquida"]))
    k2.metric("Margem de Contribuição", fmt_brl(res["margem_contribuicao"]), fmt_pct(res["margem_pct"]))
    k3.metric("Custeio Variável", fmt_brl(res["resultado_variavel"]))
    k4.metric("Custeio por Absorção", fmt_brl(res["resultado_absorcao"]), f"Estoque: {fmt_brl(res['custos_fixos_estoque_final'])}")

    exibir_diagnostico(res)

    pe1, pe2, pe3, pe4 = st.columns(4)
    pe1.metric("PE em Quantidade", fmt_un(res["pe_quantidade"]))
    pe2.metric("PE em Valor (R$)", fmt_brl(res["pe_valor"]) if res["pe_valor"] is not None else "N/A")
    pe3.metric("PE s/ Depreciação", fmt_un(res["pe_sem_depreciacao_un"]))
    pe4.metric("Margem de Segurança", fmt_un(res["margem_seguranca_un"]))

    st.caption(
        f"Rateios aplicados: Cubagem = **{fmt_pct(res['percentual_cubagem'] * 100, 2)}** "
        f"(Refrigeração: {fmt_brl(res['custo_refrigeracao'])}) | "
        f"Tempo dedicado = **{res['horas_totais']:.2f}h** "
        f"(Mão de obra: {fmt_brl(res['mao_de_obra_rateada_rs'])})"
    )

    exibir_graficos(item_atual, res)

    relatorio_txt = gerar_relatorio_txt(fixos, item_atual, res)
    st.download_button(
        label="Baixar Diagnóstico (.txt)",
        data=relatorio_txt.encode("utf-8"),
        file_name="diagnostico_pbm.txt",
        mime="text/plain",
    )

with aba2:
    st.subheader("Análise de Variação e Cenários (Base, Pessimista e Otimista)")
    st.caption("Compara o cenário atual com cenários simulados aplicando variações percentuais em custos variáveis e vendas.")

    c_sim1, c_sim2, c_sim3 = st.columns(3)
    with c_sim1:
        vendas_sim = st.number_input("Vendas simuladas no cenário 'E se...' (un.)", min_value=0, value=max(0, int(vendas_mes) - 2), step=1)
    with c_sim2:
        var_custo_var_pess = st.number_input("Pessimista: variação custos variáveis (%)", value=15.0, step=1.0)
    with c_sim3:
        var_custo_var_otim = st.number_input("Otimista: variação custos variáveis (%)", value=-5.0, step=1.0)

    item_sim = item_atual.copy()
    item_sim["nome_item"] = f"{item_atual['nome_item']} (Simulado)"
    item_sim["vendas_mes"] = vendas_sim
    item_sim["estoque_final"] = max(0, int(item_sim["entradas_mes"]) - int(vendas_sim))

    item_pess = item_atual.copy()
    item_pess["cmv_unitario"] = item_atual["cmv_unitario"] * (1.0 + var_custo_var_pess / 100.0)
    item_pess["embalagem_unitaria"] = item_atual["embalagem_unitaria"] * (1.0 + var_custo_var_pess / 100.0)
    item_pess["vendas_mes"] = max(0, int(vendas_mes) - 1)

    item_otim = item_atual.copy()
    item_otim["cmv_unitario"] = item_atual["cmv_unitario"] * (1.0 + var_custo_var_otim / 100.0)
    item_otim["embalagem_unitaria"] = item_atual["embalagem_unitaria"] * (1.0 + var_custo_var_otim / 100.0)
    item_otim["vendas_mes"] = int(vendas_mes) + 2

    cenarios = [
        ("Cenário Base (Simulador)", calcular_custeio(fixos, item_atual)),
        ("Cenário 'E se...' (Vendas ajustadas)", calcular_custeio(fixos, item_sim)),
        ("Pessimista", calcular_custeio(fixos, item_pess)),
        ("Otimista", calcular_custeio(fixos, item_otim)),
    ]

    tabela_cenarios = []
    for nome_cen, r_cen in cenarios:
        tabela_cenarios.append({
            "Cenário": nome_cen,
            "Margem Contribuição": fmt_brl(r_cen["margem_contribuicao"]),
            "Custos Fixos Aprop.": fmt_brl(r_cen["custos_fixos_apropriados"]),
            "Resultado (Variável)": fmt_brl(r_cen["resultado_variavel"]),
            "PE (Quantidade)": fmt_un(r_cen["pe_quantidade"]),
            "PE (Valor)": fmt_brl(r_cen["pe_valor"]) if r_cen["pe_valor"] is not None else "N/A",
        })

    st.table(tabela_cenarios)

with aba3:
    st.subheader("Como ler os resultados sem complicação")
    st.markdown(
        """
        * **Margem de Contribuição:** diferença entre o preço líquido/receita e os custos variáveis (CMV e embalagem térmica); mostra quanto sobra para cobrir os custos fixos apropriados e gerar lucro.
        * **Custeio Variável:** abate todos os custos fixos apropriados do período de uma só vez, sendo o modelo indicado para tomada de decisão de curto prazo.
        * **Custeio por Absorção:** rateia os custos fixos pelas unidades movimentadas/repostas, mantendo a parcela das unidades que ficam no estoque final ativada no estoque até a venda.
        * **Ponto de Equilíbrio (CVL):** volume mínimo de vendas (*PE em quantidade*) ou faturamento (*PE em valor*) necessário para que o resultado seja zero (`Receita = Custos Variáveis + Custos Fixos`). O *PE sem depreciação* desconsidera o gasto não desembolsável de depreciação.
        """
    )

    st.divider()
    st.subheader("Memórias de Cálculo Aplicadas")

    st.markdown("#### 1. Rateio de Refrigeração (Frigobar)")
    st.markdown(
        """
        * **Percentual de cubagem:** `(Qtd. média p/ cubagem × Volume por unidade) ÷ Capacidade do frigobar`
        * **Energia do equipamento (R$/mês):** `Consumo mensal (kWh) × Tarifa de energia (R$/kWh)`
        * **Parcelas rateadas (energia, manutenção e depreciação):** `Valor mensal do gasto × Percentual de cubagem`
        * **Custo total de refrigeração:** `Energia rateada + Manutenção rateada + Depreciação rateada`
        """
    )

    st.markdown("#### 2. Rateio de Mão de Obra Operacional")
    st.markdown(
        """
        * **Custo-hora da equipe:** `Folha mensal da equipe ÷ Jornada mensal por pessoa`
        * **Horas dedicadas no mês:** `(Vendas × Tempo de atendimento ÷ 60) + (Entradas × Tempo de recebimento ÷ 60)`
        * **Mão de obra rateada:** `Horas totais × Custo-hora da equipe`
        """
    )

    st.markdown("#### 3. Margem, Custos Fixos e Resultados")
    st.markdown(
        """
        * **Custos fixos apropriados:** `Custo de refrigeração + Mão de obra rateada`
        * **Receita líquida:** `Vendas no mês × Preço líquido PBM`
        * **Custos variáveis totais:** `(Vendas no mês × CMV unitário) + (Vendas no mês × Embalagem unitária)`
        * **Margem de contribuição:** `Receita líquida − Custos variáveis totais`
        * **Resultado (Custeio Variável):** `Margem de contribuição − Custos fixos apropriados`
        * **Custo fixo unitário (Absorção):** `Custos fixos apropriados ÷ Base de rateio` (onde a base prioriza *Entradas no mês* quando `> 0`)
        * **Custos fixos no estoque final:** `Custo fixo unitário (Absorção) × Estoque final`
        * **Resultado (Custeio por Absorção):** `Margem de contribuição − (Custo fixo unitário [Absorção] × Vendas no mês)`
        """
    )

    st.markdown("#### 4. Ponto de Equilíbrio e Margem de Segurança (CVL)")
    st.markdown(
        """
        * **PE em quantidade:** `Custos fixos apropriados ÷ Margem de contribuição unitária`
        * **PE em valor (R$):** `Custos fixos apropriados ÷ (Margem de contribuição % ÷ 100)`
        * **PE sem depreciação:** `(Custos fixos apropriados − Depreciação rateada) ÷ Margem de contribuição unitária`
        * **Margem de segurança operacional:** `Vendas no mês − PE em quantidade`
        """
    )
