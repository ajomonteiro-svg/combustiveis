# combustiveis
# copiar isto para o terminal para fazer upload das alterações

git add .
git commit -m "Descrição da alteração"
git push origin main


# para atualizar

python precos_combustivel.py              # recolhe preços de hoje e atualiza o dashboard
python precos_combustivel.py --so-dashboard   # só regenera o dashboard a partir da BD
python precos_combustivel.py --demo       # dados fictícios (BD/HTML separados) para pré-visualizar