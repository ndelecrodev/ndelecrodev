#!/usr/bin/env python3
"""Gera o cartão de sequência de contribuições, sem serviço de terceiros.

Mostra o total de contribuições de toda a conta, a sequência atual (dias seguidos
até hoje) e a maior sequência já registrada. Saída: streak.svg e streak-dark.svg.

Uso: streak.py <usuario> <pasta-de-saida>
Lê o token de GH_TOKEN ou GITHUB_TOKEN. Sem token, usa dados de exemplo.
"""
import datetime as dt, json, os, random, sys, urllib.request

W, H = 880, 190
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
TEMAS = {
    "claro": dict(bg="#ffffff", borda="#d0d7de", texto="#1f2328", suave="#656d76", trilho="#eaeef2", linha="#d8dee4", acento="#0969da"),
    "escuro": dict(bg="#0d1117", borda="#21262d", texto="#e6edf3", suave="#8b949e", trilho="#21262d", linha="#21262d", acento="#58a6ff"),
}


def consulta(token, query, variaveis):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query, "variables": variaveis}).encode(),
                                 {"Authorization": f"bearer {token}", "Content-Type": "application/json"})
    resposta = json.load(urllib.request.urlopen(req, timeout=30))
    if "errors" in resposta:
        raise RuntimeError(resposta["errors"])
    return resposta["data"]["user"]


def buscar(user):
    """Devolve a lista ordenada de (data, contribuições) de todos os anos da conta."""
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    hoje = dt.datetime.now(dt.timezone.utc).date()
    if not token:
        rnd = random.Random(7)
        return hoje, [(hoje - dt.timedelta(days=i), 0 if rnd.random() < .45 else rnd.randint(1, 9)) for i in range(420, -1, -1)]
    anos = consulta(token, "query($u:String!){user(login:$u){contributionsCollection{contributionYears}}}",
                    {"u": user})["contributionsCollection"]["contributionYears"]
    q = ("query($u:String!,$de:DateTime!,$ate:DateTime!){user(login:$u){contributionsCollection(from:$de,to:$ate)"
         "{contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}")
    dias = {}
    for ano in anos:
        d = consulta(token, q, {"u": user, "de": f"{ano}-01-01T00:00:00Z", "ate": f"{ano}-12-31T23:59:59Z"})
        for semana in d["contributionsCollection"]["contributionCalendar"]["weeks"]:
            for dia in semana["contributionDays"]:
                dias[dt.date.fromisoformat(dia["date"])] = dia["contributionCount"]
    return hoje, sorted((d, n) for d, n in dias.items() if d <= hoje)


def sequencias(dias):
    """Agrupa os dias com contribuição em sequências consecutivas: lista de (início, fim, tamanho)."""
    ativos = [d for d, n in dias if n > 0]
    blocos = []
    for d in ativos:
        if blocos and (d - blocos[-1][1]).days == 1:
            blocos[-1][1] = d
            blocos[-1][2] += 1
        else:
            blocos.append([d, d, 1])
    return blocos


def data_curta(d, com_ano):
    return f"{d.day} {MESES[d.month - 1]}" + (f" {d.year}" if com_ano else "")


def intervalo(inicio, fim, hoje):
    if inicio is None:
        return "sem registro"
    fim_txt = "hoje" if fim == hoje else data_curta(fim, True)
    return f"{data_curta(inicio, inicio.year != fim.year)} – {fim_txt}"


def calcular(hoje, dias):
    total = sum(n for _, n in dias)
    primeiro = next((d for d, n in dias if n > 0), None)
    blocos = sequencias(dias)
    maior = max(blocos, key=lambda b: b[2], default=None)
    # a sequência atual continua viva se o último dia com contribuição foi hoje ou ontem
    atual = blocos[-1] if blocos and (hoje - blocos[-1][1]).days <= 1 else None
    return dict(total=total, desde=primeiro,
                atual=(atual[2] if atual else 0), atual_int=intervalo(atual[0], atual[1], hoje) if atual else "sem sequência ativa",
                maior=(maior[2] if maior else 0), maior_int=intervalo(maior[0], maior[1], hoje) if maior else "sem registro")


def desenhar(c, t):
    R = 34
    perimetro = 2 * 3.14159 * R
    prog = min(1, c["atual"] / max(c["maior"], 1)) if c["atual"] else 0.03
    desde = f"desde {MESES[c['desde'].month - 1]} {c['desde'].year}" if c["desde"] else "sem registro"

    def coluna(x, valor, nome, detalhe, atraso):
        return (f'<g class="num" style="animation-delay:{atraso}s"><text x="{x}" y="116" text-anchor="middle" font-size="36" font-weight="700" fill="{t["texto"]}">{valor}</text>'
                f'<text x="{x}" y="150" text-anchor="middle" font-size="14" font-weight="600" fill="{t["acento"]}">{nome}</text>'
                f'<text x="{x}" y="170" text-anchor="middle" font-size="12" fill="{t["suave"]}">{detalhe}</text></g>')

    anel = (f'<g class="num" style="animation-delay:.15s"><g transform="translate(440 98)">'
            f'<circle r="{R}" fill="none" stroke="{t["trilho"]}" stroke-width="7"/>'
            f'<circle class="ring" r="{R}" fill="none" stroke="{t["acento"]}" stroke-width="7" stroke-linecap="round" transform="rotate(-90)" '
            f'stroke-dasharray="{perimetro * prog:.1f} {perimetro:.1f}"/>'
            f'<text y="11" text-anchor="middle" font-size="30" font-weight="700" fill="{t["texto"]}">{c["atual"]}</text></g>'
            f'<text x="440" y="150" text-anchor="middle" font-size="14" font-weight="600" fill="{t["acento"]}">Sequência atual</text>'
            f'<text x="440" y="170" text-anchor="middle" font-size="12" fill="{t["suave"]}">{c["atual_int"]}</text></g>')
    css = (".num{opacity:0;animation:ap .7s ease-out forwards}.ring{animation:giro 1.2s ease-out both}"
           "@keyframes ap{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}@keyframes giro{from{stroke-dasharray:0 999}}"
           "@media (prefers-reduced-motion:reduce){.num{animation:none;opacity:1}.ring{animation:none}}")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="Contribuições: {c["total"]} no total, sequência atual de {c["atual"]} dias e maior sequência de {c["maior"]} dias">'
            f'<style>{css}</style><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="10" fill="{t["bg"]}" stroke="{t["borda"]}"/>'
            f'<g font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">'
            f'<text x="36" y="40" font-size="14" font-weight="600" fill="{t["acento"]}" letter-spacing="1.2">SEQUÊNCIA DE CONTRIBUIÇÕES</text>'
            f'<line x1="293" y1="62" x2="293" y2="{H - 24}" stroke="{t["linha"]}"/><line x1="587" y1="62" x2="587" y2="{H - 24}" stroke="{t["linha"]}"/>'
            f'{coluna(146, c["total"], "Total de contribuições", desde, 0)}{anel}'
            f'{coluna(734, c["maior"], "Maior sequência", c["maior_int"], .3)}</g></svg>')


def main():
    user, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    hoje, dias = buscar(user)
    dados = calcular(hoje, dias)
    for nome, suf in (("claro", ""), ("escuro", "-dark")):
        caminho = os.path.join(out, f"streak{suf}.svg")
        open(caminho, "w", encoding="utf-8").write(desenhar(dados, TEMAS[nome]))
        print("gerado", caminho)


if __name__ == "__main__":
    main()
