# Flow: mapa mínimo de produção

Data: 2026-10-22. Estado: mapa parcial; não constitui validação do browser atual.

## Objetivo e evidência

Este projeto gera **imagens estáticas**, quatro variantes por frame, e monta o vídeo localmente. Não migrar para Ingredients to Video, Frames to Video ou Scenebuilder: são outros produtos/percurso e não resolvem o problema atual.

- **Código observado:** leitura dos scripts locais antes das alterações em curso. Descreve o comportamento implementado, não prova que cada clique funciona.
- **Histórico observado:** resultados e falhas registados na sessão/logs; precisam de confirmação após alterações da UI.
- **Documentado:** páginas públicas; não prova disponibilidade na conta atual.
- **Por verificar:** exige inspeção do único controlador do browser.

## Percurso e gates

| Etapa | Ação mínima | Confirmação obrigatória | Evidência / falha conhecida |
|---|---|---|---|
| Contexto | Abrir projeto YT e coleção microwave-door-mesh-v3 uma vez | URL/projeto e coleção efetivamente selecionados | `scripts/flow_gen.py`, `PROJECT_URL`, `COLLECTION`, `fresh_session`; título Flow sozinho não prova coleção |
| Personagem | Reutilizar comando de um piloto original F001/F003/F019/F025 identificado pelo prompt exato | Chip de personagem derivado desse piloto no composer | Histórico: reutilização via JS funcionou. `reuse_command_with_character`/`has_character_chip` antigos aceitam qualquer asb: insuficiente |
| Ingredientes | Conservar chips corretos; pesquisar apenas os que faltam; menu do tile → Adicionar ao comando | Pesquisa aplicada, alvo inequívoco e UUID inserido igual ao aprovado | `gallery_search`, `tile_add_to_prompt`, `add_refs_for`; ignorar retorno da pesquisa originou varrimentos errados |
| Limpeza | Remover apenas chips excedentes do composer | Conjunto final exato, sem alterar qualquer mídia | `remove_chip`, `remove_chip_src`; nunca confundir remoção de referência com mover mídia para lixo |
| Prompt | Preencher uma vez depois de eventual reutilização | Texto final corresponde ao ID do frame | `set_prompt_text`; `fill_prompt` limpa chips, não usar para atualizar sessão preparada |
| Opções | Configurar apenas quando necessário | Imagem, modelo autorizado, 9:16, x4 e indicação explícita de 0 créditos | `set_settings`, `settings_state`; presença do container de overlay não prova painel aberto |
| Envio | Focar botão Iniciar geração e enviar SPACE | Um início de geração confirmado antes de esperar resultados | Histórico: mecanismo funcionou; `generate`, `GEN_RPC`. Não repetir envio se início ficar ambíguo |
| Resultados | Associar quatro imagens ao início confirmado | Quatro identidades únicas, excluindo ingredientes e lotes anteriores | `net_generation_images`, `wait_new_images`; leitura de log de rede apenas, sem chamadas internas |
| Gravação | Descarregar para destino ainda inexistente | PNGs decodificáveis, dimensão retrato esperada e lote completo | `download`; 768×1376 observado, render recorta para 1080×1920. Não basta existir uma pasta |
| Próximo frame | Manter sessão e mudar apenas diferenças | Contexto, referências, prompt e custo novamente válidos | Otimização proposta; ganho ainda não medido em dois frames consecutivos |

## Recuperação

- Pesquisa falha, alvo ambíguo ou ingrediente incorreto: abortar preparação, sem procurar menus globais por tentativa.
- Duas falhas consecutivas: parar lote, guardar diagnóstico e checkpoint; não continuar outros 20 frames.
- Aba perdida: recuperar contexto e validar novamente; não continuar comandos numa página vazia.
- Início ambíguo: reconciliar resultados existentes antes de repetir; evitar gerações duplicadas.
- Aviso de mídia movida para lixo: tentar **Anular**, confirmar recuperação e parar. **Ignorar não restaura mídia.**
- Créditos não demonstrados como zero: parar, sem comprar ou alterar plano.
- Nunca apagar mídia, sobrescrever candidatos/aprovados ou publicar. Aprovações F002/F004/F005 historicamente incorretas não são pilotos canónicos.

## Capacidades ainda não verificadas para esta conta/UI

Reutilização dedicada de conjuntos de ingredientes, atalhos específicos, anexo direto confiável, downloads em lote e comportamento de preservação do composer entre gerações. Inspecionar controlos existentes sem gerar nem mover mídia; não implementar baseado apenas no nome de uma funcionalidade.

Referências públicas: <https://labs.google/fx/tools/flow> e <https://labs.google/fx/tools/flow/changelogs>. A disponibilidade de funcionalidades de vídeo não comprova equivalência ao percurso de imagem estática.

## Aceitação da otimização

Executar F006 e F008 somente se continuam sem candidatos/aprovações, quatro variantes cada, com referências exatas e custo zero. Medir preparação, envio, espera do Flow, download e total; confirmar que o segundo não recarrega desnecessariamente. Comparar com F012 histórico de 88 s e lote anterior de 57 min 52 s com apenas 1/28 concluído. Só depois continuar produção. Meta de 30 min não é garantia; registar tempo real e falhas, sem extrapolar só a partir do melhor caso.
