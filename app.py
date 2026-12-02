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
        "custos_fixos_estoque_final
