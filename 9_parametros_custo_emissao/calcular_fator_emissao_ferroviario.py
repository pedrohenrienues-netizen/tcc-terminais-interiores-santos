import os
import openpyxl

# Calcula o fator de emissao de CO2 do modal ferroviario a partir do consumo
# de combustivel reportado no Anuario Estatistico Ferroviario da ANTT
# (pasta anuario_ferroviario_antt/, um arquivo por concessionaria).
#
# NOTA METODOLOGICA IMPORTANTE: dentro de cada planilha da ANTT, a aba 2.4.3
# rotula os valores como "L/milhoes de TKU", mas a aba 2.4.6 usa os MESMOS
# valores numericos rotulados como "por Milhares de TKU" -- uma contradicao
# no proprio arquivo oficial da ANTT. Validamos por ordem de grandeza contra
# o benchmark internacional de eficiencia ferroviaria (~5.000 L/milhao TKU
# para ferrovia de carga nos EUA): a interpretacao correta e "por milhares
# de TKU" (a interpretacao "por milhoes" geraria um fator de emissao 1000x
# menor que qualquer valor de literatura, o que e implausivel).

PASTA_ANUARIO = os.path.join(os.path.dirname(__file__), "anuario_ferroviario_antt")
FATOR_EMISSAO_DIESEL = 2.603  # kgCO2/L, fator de combustao padrao (GHG Protocol/IPCC)


def fator_emissao_concessionaria(caminho_arquivo):
    wb = openpyxl.load_workbook(caminho_arquivo, read_only=True, data_only=True)
    ws = wb["2.4.3"]  # Consumo de combustivel, "L por mil TKU" (ver nota acima)
    linhas = [row[1:] for row in ws.iter_rows(values_only=True) if row[1] is not None and isinstance(row[1], int)]
    validos = [(ano, media) for ano, media, *_ in linhas if media not in (None, 0)]
    if not validos:
        return None, None
    ano, l_por_mil_tku = validos[-1]
    kgco2_por_ton_km = (l_por_mil_tku / 1000) * FATOR_EMISSAO_DIESEL
    return ano, kgco2_por_ton_km * 1000  # retorna em gCO2/ton.km


def main():
    resultados = []
    for arquivo in sorted(os.listdir(PASTA_ANUARIO)):
        if not arquivo.endswith(".xlsx") or "Plano" in arquivo:
            continue
        sigla = arquivo.split(" - ")[0]
        ano, g_co2_ton_km = fator_emissao_concessionaria(os.path.join(PASTA_ANUARIO, arquivo))
        resultados.append((sigla, ano, g_co2_ton_km))

    resultados.sort(key=lambda r: (r[2] is None, r[2]))

    print(f"{'Concessionaria':16}{'Ano':6}{'gCO2/ton.km':14}")
    for sigla, ano, valor in resultados:
        if valor is not None:
            print(f"{sigla:16}{ano:<6}{valor:<14.2f}")
        else:
            print(f"{sigla:16}sem dados")

    rmp = next((v for s, a, v in resultados if s == "RMP"), None)
    print(f"\nFator adotado no TCC (RMP, malha que liga aos terminais candidatos e ao Porto de Santos): {rmp:.2f} gCO2/ton.km")
    print(
        "Nota: a variancia entre concessionarias e grande (quase 20x, de ferrovias "
        "dedicadas de minerio como EFC/EFVM ate malhas de trafego misto como RMO/RMC), "
        "por isso NAO se usou uma media nacional -- o fator da RMP foi adotado por ser "
        "o trecho que toda a carga destinada aos terminais candidatos efetivamente usa."
    )


if __name__ == "__main__":
    main()
