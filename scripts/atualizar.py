#!/usr/bin/env python3
"""Lê as páginas de candidatos × vagas dos editais e atualiza site/data.json.

As chaves de acesso das páginas NÃO ficam no repositório: vêm do secret
EDITAIS_CHAVES (as 10 chaves, na ordem dos editais, separadas por vírgula ou quebra de linha).
"""
import html, json, os, re, sys, time, unicodedata, urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "site" / "data.json"
UNIDADES = RAIZ / "site" / "unidades"
EDITAIS = json.loads((RAIZ / "scripts" / "editais.json").read_text(encoding="utf-8"))
BASE = os.environ.get("EDITAIS_BASE", "https://www.provaecomprova.com/concurso/?r=admin/candidatovaga&niveis=3&chave=")
BRT = timezone(timedelta(hours=-3))


def baixar(url, tentativas=3):
    for t in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (painel-editais-faetec)"})
            with urllib.request.urlopen(req, timeout=60) as r:
                bruto = r.read()
                cs = r.headers.get_content_charset() or "utf-8"
                return bruto.decode(cs, errors="replace")
        except Exception as e:  # noqa: BLE001
            print(f"  tentativa {t + 1} falhou: {e}", file=sys.stderr)
            time.sleep(5 * (t + 1))
    return None


def limpa(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", s))).strip()


def ler_pagina(pagina):
    h = re.search(r"<h4[^>]*>([\s\S]*?)</h4>", pagina, re.I)
    cab = limpa(h.group(1)) if h else ""
    m = re.match(r"EDITAL\s+([\d.]+-\d+)\s*[-–]\s*(.*)", cab, re.I)
    linhas, total = [], None
    for tr in re.findall(r"<tr[\s\S]*?</tr>", pagina, re.I):
        cel = [limpa(c) for c in re.findall(r"<t[dh][^>]*>([\s\S]*?)</t[dh]>", tr, re.I)]
        tot = re.search(r"Total:\s*([\d.]+)", " ".join(cel), re.I)
        if tot:
            total = int(tot.group(1).replace(".", ""))
            continue
        if len(cel) >= 5 and cel[0].isdigit() and cel[1].isdigit():
            linhas.append([int(cel[0]), int(cel[1]), cel[2], cel[3], " ".join(cel[4:])])
    soma = sum(r[1] for r in linhas)
    if total is not None and soma != total:
        raise ValueError(f"soma dos inscritos ({soma}) diferente do total da página ({total})")
    if not linhas:
        raise ValueError("nenhuma linha encontrada na tabela")
    return {"code": m.group(1) if m else "", "title": m.group(2) if m else cab, "rows": linhas}


def slug(nome):
    s = unicodedata.normalize("NFD", nome).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def gerar_unidades(dados, gravar_hoje):
    """Gera site/unidades/<slug>.json com os dados de cada unidade (para o link só da unidade).

    O histórico de cada unidade continua de um dia para o outro. Ao criar o arquivo de uma
    unidade, os dias anteriores são recuperados do histórico geral quando a unidade é a única
    de todos os editais em que aparece (nesse caso o total do edital é o total dela)."""
    UNIDADES.mkdir(parents=True, exist_ok=True)
    editais = dados["editais"]
    nomes = sorted({r[2] for e in editais for r in e["rows"]})
    dia = dados["updated"][:10]
    mudou, indice = False, []
    for nome in nomes:
        eds = []
        for e in editais:
            rows = [r for r in e["rows"] if r[2] == nome]
            if rows:
                eds.append({**e, "rows": rows})
        arq = UNIDADES / f"{slug(nome)}.json"
        antigo = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None
        if antigo is not None:
            hist = antigo.get("history", [])
        else:
            sozinha = all({r[2] for r in e["rows"]} == {nome} for e in editais if any(r[2] == nome for r in e["rows"]))
            chaves = [f"{e['n']:02d}" for e in eds]
            hist = [{"date": h["date"], "t": {k: h["t"][k] for k in chaves if k in h["t"]}}
                    for h in dados.get("history", []) if h["date"] != dia] if sozinha else []
        if gravar_hoje:
            t = {f"{e['n']:02d}": [sum(r[0] for r in e["rows"]), sum(r[1] for r in e["rows"])] for e in eds}
            hist = sorted([h for h in hist if h["date"] != dia] + [{"date": dia, "t": t}], key=lambda h: h["date"])
        novo = {"updated": dados["updated"], "unit": nome, "editais": eds, "history": hist}
        if antigo is None or antigo.get("editais") != eds or antigo.get("history") != hist:
            mudou = True
        if antigo != novo:
            arq.write_text(json.dumps(novo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        indice.append({"unidade": nome, "arquivo": arq.name, "link": "?u=" + slug(nome)})
    (UNIDADES / "index.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    return mudou


def main():
    if "--so-unidades" in sys.argv:
        dados = json.loads(DADOS.read_text(encoding="utf-8"))
        gerar_unidades(dados, gravar_hoje=True)
        print("Arquivos das unidades gerados a partir de site/data.json.")
        return
    chaves = [c.strip() for c in re.split(r"[,\n;]", os.environ.get("EDITAIS_CHAVES", "")) if c.strip()]
    if len(chaves) != len(EDITAIS):
        sys.exit(f"EDITAIS_CHAVES deve ter {len(EDITAIS)} chaves (encontrei {len(chaves)}).")
    antigo = json.loads(DADOS.read_text(encoding="utf-8")) if DADOS.exists() else {"editais": [], "history": []}
    ant_por_n = {e["n"]: e for e in antigo.get("editais", [])}

    editais, falhas = [], []
    for ed, chave in zip(EDITAIS, chaves):
        n = ed["n"]
        cod = f"2027.1-{n:02d}"
        print(f"Edital {n:02d}…")
        try:
            pagina = baixar(BASE + chave)
            if pagina is None:
                raise ValueError("página não respondeu")
            p = ler_pagina(pagina)
            editais.append({"n": n, "code": p["code"] or cod, "short": ed["short"], "title": p["title"], "rows": p["rows"]})
            print(f"  {len(p['rows'])} ofertas, {sum(r[1] for r in p['rows'])} inscritos")
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{n:02d}: {e}")
            print(f"  FALHOU: {e} — mantendo a última leitura", file=sys.stderr)
            velho = ant_por_n.get(n, {"n": n, "code": cod, "short": ed["short"], "title": "", "rows": []})
            editais.append({**velho, "short": ed["short"]})

    agora = datetime.now(BRT)
    hist = antigo.get("history", [])
    if not falhas:
        dia = agora.strftime("%Y-%m-%d")
        t = {f"{e['n']:02d}": [sum(r[0] for r in e["rows"]), sum(r[1] for r in e["rows"])] for e in editais}
        hist = [h for h in hist if h["date"] != dia] + [{"date": dia, "t": t}]
        hist.sort(key=lambda h: h["date"])

    novo = {"updated": agora.isoformat(timespec="minutes"), "editais": editais, "history": hist}
    mudou = editais != antigo.get("editais") or hist != antigo.get("history")
    DADOS.write_text(json.dumps(novo, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mudou = gerar_unidades(novo, gravar_hoje=not falhas) or mudou

    total = sum(r[1] for e in editais for r in e["rows"])
    print(f"Total: {total} inscritos. Dados {'mudaram' if mudou else 'iguais à última leitura'}.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"changed={'true' if mudou else 'false'}\n")
    if falhas:
        print("Editais não lidos: " + "; ".join(falhas), file=sys.stderr)
        if len(falhas) == len(EDITAIS):
            sys.exit(1)


if __name__ == "__main__":
    main()
