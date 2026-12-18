# Painel de inscrições — editais FAETEC 2027.1

Painel com inscritos, vagas e candidatos por vaga dos 10 editais de ingresso 2027.1,
com filtros por edital, nível de ensino, tipo de unidade, unidade, curso, turno e situação.

- `site/` — a página (`index.html`) e os dados (`data.json`) publicados no GitHub Pages.
- `scripts/atualizar.py` — lê as páginas de candidatos × vagas e atualiza `site/data.json`.
- `.github/workflows/atualizar.yml` — roda o script a cada hora e publica o site.

## Configuração (uma vez)

1. **Secret com as chaves**: *Settings → Secrets and variables → Actions → New repository secret*.
   Nome `EDITAIS_CHAVES`; valor: as 10 chaves das páginas, na ordem dos editais 01 a 10,
   separadas por vírgula. As chaves ficam só no secret, nunca no código.
2. **Pages**: *Settings → Pages → Build and deployment → Source: GitHub Actions*.
3. **Primeira execução**: *Actions → Atualizar e publicar painel → Run workflow*.

O endereço do site aparece em *Settings → Pages* (algo como `https://<usuario>.github.io/painel-editais-faetec/`).

## Atualização

O workflow roda sozinho a cada hora, e a página aberta procura dados novos a cada 3 minutos (sem precisar recarregar). Cada dia guarda um ponto no histórico
(o gráfico "Evolução das inscrições"). Se uma página não responder, o painel mantém
a última leitura daquele edital e o dia não entra no histórico.
Para mudar a frequência, edite a linha `cron` em `.github/workflows/atualizar.yml`.
