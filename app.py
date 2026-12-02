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


def fmt_pct(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",") + "%"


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

    receita_liquida = item["vendas_mes"] * item["preco_liquido_pbm"]
    cmv_total = item["vendas_mes"] * item["cmv_unitario"]
    embalagem_total = item["vendas_mes"] * item["embalagem_unitaria"]
    custos_variaveis_totais = cmv_total + embalagem_total

    margem_contribuicao = receita_liquida - custos_variaveis_totais
    margem_unitaria = (
        margem_contribuicao / item["vendas_mes"] if item["vendas_mes"] > 0 else 0.0
    )
    margem_pct = (
        (margem_contribuicao / receita_liquida) * 100.0 if receita_liquida > 0 else 0.0
    )

    resultado_variavel = margem_contribuicao - custos_fixos_apropriados

    base_rateio_absorcao = (
        item["entradas_mes"] if item["entradas_mes"] > 0 else max(item["vendas_mes"], 1)
    )
    custo_fixo_unit_absorcao = custos_fixos_apropriados / base_rateio_absorcao
    custos_fixos_absorvidos_vendas = custo_fixo_unit_absorcao * item["vendas_mes"]
    custos_fixos_estoque_final = custo_fixo_unit_absorcao * item["estoque_final"]
    resultado_absorcao = margem_contribuicao - custos_fixos_absorvidos_vendas

    ponto_equilibrio_un = (
        custos_fixos_apropriados / margem_unitaria if margem_unitaria > 0 else None
    )

    return {
        "percentual_cubagem": percentual_cubagem,
        "custo_refrigeracao": custo_refrigeracao,
        "custo_hora_equipe": custo_hora_equipe,
        "horas_totais": horas_totais,
        "mao_de_obra_rateada_rs": mao_de_obra_rateada_rs,
        "custos_fixos_apropriados": custos_fixos_apropriados,
        "receita_liquida": receita_liquida,
        "cmv_total": cmv_total,
        "embalagem_total": embalagem_total,
        "custos_variaveis_totais": custos_variaveis_totais,
        "margem_contribuicao": margem_contribuicao,
        "margem_unitaria": margem_unitaria,
        "margem_pct": margem_pct,
        "resultado_variavel": resultado_variavel,
        "custos_fixos_estoque_final": custos_fixos_estoque_final,
        "resultado_absorcao": resultado_absorcao,
        "ponto_equilibrio_un": ponto_equilibrio_un,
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


st.title("Diagnóstico de Custos • Medicamentos Termolábeis (PBM)")
st.caption("Ferramenta de apoio gerencial para avaliar margem, rateio de estrutura e estoque.")

with st.sidebar:
    st.header("Parâmetros Fixos da Loja")
    st.caption("Frigobar, manutenção rotineira e base da equipe.")
    fixos = {
        "capacidade_freezer_litros": st.number_input("Capacidade do frigobar (L)", min_value=1.0, value=PADRAO_FIXOS["capacidade_freezer_litros"], step=1.0),
        "consumo_freezer_kwh_mes": st.number_input("Consumo do frigobar (kWh/mês)", min_value=0.0, value=PADRAO_FIXOS["consumo_freezer_kwh_mes"], step=1.0),
        "tarifa_energia_kwh": st.number_input("Tarifa de energia (R$/kWh)", min_value=0.0, value=PADRAO_FIXOS["tarifa_energia_kwh"], step=0.01, format="%.4f"),
        "manutencao_mensal_rs": st.number_input("Manutenção rotineira (R$/mês)", min_value=0.0, value=PADRAO_FIXOS["manutencao_mensal_rs"], step=5.0),
        "depreciacao_mensal_rs": st.number_input("Depreciação mensal (R$/mês)", min_value=0.0, value=PADRAO_FIXOS["depreciacao_mensal_rs"], step=0.5),
        "folha_equipe_rs": st.number_input("Folha mensal da equipe (R$)", min_value=0.0, value=PADRAO_FIXOS["folha_equipe_rs"], step=50.0),
        "jornada_mensal_horas": st.number_input("Jornada mensal por pessoa (h)", min_value=1.0, value=PADRAO_FIXOS["jornada_mensal_horas"], step=4.0),
    }

aba1, aba2, aba3 = st.tabs(["Simulador & Diagnóstico", "Teste de Cenários ('E se...')", "Guia Rápido"])

with aba1:
    col_e1, col_e2, col_e3 = st.columns(3)
    with col_e1:
        nome_item = st.text_input("Medicamento / Simulação", value=PADRAO_ITEM["nome_item"])
        preco_liquido_pbm = st.number_input("Preço líquido PBM (R$/un.)", min_value=0.0, value=PADRAO_ITEM["preco_liquido_pbm"], step=1.0)
        cmv_unitario = st.number_input("CMV unitário (R$/un.)", min_value=0.0, value=PADRAO_ITEM["cmv_unitario"], step=1.0)
        embalagem_unitaria = st.number_input("Embalagem térmica (R$/un.)", min_value=0.0, value=PADRAO_ITEM["embalagem_unitaria"], step=0.5)
    with col_e2:
        entradas_mes = st.number_input("Entradas no mês (un.)", min_value=0, value=PADRAO_ITEM["entradas_mes"], step=1)
        vendas_mes = st.number_input("Vendas no mês (un.)", min_value=0, value=PADRAO_ITEM["vendas_mes"], step=1)
        estoque_final = st.number_input("Estoque final (un.)", min_value=0, value=PADRAO_ITEM["estoque_final"], step=1)
        if vendas_mes > entradas_mes:
            st.caption("⚠️ Vendas maiores que entradas (considere estoque inicial anterior).")
    with col_e3:
        qtd_media_cubagem = st.number_input("Qtd. média p/ cubagem (un.)", min_value=0.0, value=PADRAO_ITEM["qtd_media_cubagem"], step=0.5)
        volume_item_litros = st.number_input("Volume por unidade (L)", min_value=0.0, value=PADRAO_ITEM["volume_item_litros"], step=0.01)
        tempo_atendimento_min = st.number_input("Atendimento por venda (min)", min_value=0.0, value=PADRAO_ITEM["tempo_atendimento_min"], step=1.0)
        tempo_recebimento_min = st.number_input("Recebimento por entrada (min)", min_value=0.0, value=PADRAO_ITEM["tempo_recebimento_min"], step=1.0)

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

    pe_texto = (
        f"{res['ponto_equilibrio_un']:.1f} un.".replace(".", ",")
        if res["ponto_equilibrio_un"] is not None
        else "N/A (margem unitária ≤ 0)"
    )
    st.caption(
        f"Rateios aplicados: Cubagem = **{fmt_pct(res['percentual_cubagem'] * 100)}** "
        f"(Refrigeração: {fmt_brl(res['custo_refrigeracao'])}) | "
        f"Tempo dedicado = **{res['horas_totais']:.2f}h** "
        f"(Mão de obra: {fmt_brl(res['mao_de_obra_rateada_rs'])}) | "
        f"Ponto de equilíbrio operacional = **{pe_texto}**"
    )
    exibir_graficos(item_atual, res)

with aba2:
    st.subheader("Simulação Rápida: Cenário Atual vs. 'E se...'")
    c_sim1, c_sim2 = st.columns(2)
    with c_sim1:
        vendas_sim = st.number_input("Simular vendas no mês (un.)", min_value=0, value=max(0, int(vendas_mes) - 2), step=1)
    with c_sim2:
        tempo_atend_sim = st.number_input("Simular tempo de atendimento por venda (min)", min_value=0.0, value=float(tempo_atendimento_min) + 10.0, step=1.0)

    item_sim = item_atual.copy()
    item_sim["nome_item"] = f"{item_atual['nome_item']} (Cenário 'E se...')"
    item_sim["vendas_mes"] = vendas_sim
    item_sim["estoque_final"] = max(0, int(item_sim["entradas_mes"]) - int(vendas_sim))
    item_sim["tempo_atendimento_min"] = tempo_atend_sim

    res_base = calcular_custeio(fixos, item_atual)
    res_sim = calcular_custeio(fixos, item_sim)

    col_a, col_b = st.columns(2)
    with col_a:
        st.markdown(f"#### Base Atual ({item_atual['nome_item']})")
        st.write(f"**Margem de Contribuição:** {fmt_brl(res_base['margem_contribuicao'])}")
        st.write(f"**Custeio Variável:** {fmt_brl(res_base['resultado_variavel'])}")
        st.write(f"**Custeio por Absorção:** {fmt_brl(res_base['resultado_absorcao'])}")
    with col_b:
        st.markdown("#### Cenário Simulado")
        st.write(f"**Margem de Contribuição:** {fmt_brl(res_sim['margem_contribuicao'])}")
        st.write(f"**Custeio Variável:** {fmt_brl(res_sim['resultado_variavel'])}")
        st.write(f"**Custeio por Absorção:** {fmt_brl(res_sim['resultado_absorcao'])}")

with aba3:
    st.subheader("Como ler os resultados sem complicação")
    st.markdown(
        """
        * **Margem de Contribuição:** o que sobra da venda após pagar o custo do produto (CMV) e a embalagem térmica, ajudando a cobrir os custos fixos da estrutura.
        * **Custeio Variável:** abate todos os custos fixos apropriados do mês de uma só vez, mostrando o impacto imediato no período.
        * **Custeio por Absorção:** distribui os custos fixos pelas unidades repostas/movimentadas; a parte referente às unidades que sobram no estoque final fica "guardada" no estoque em vez de abater o resultado do mês.
        """
    )
