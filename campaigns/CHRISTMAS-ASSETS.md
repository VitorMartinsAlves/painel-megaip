# Vila de Natal 3D — arte e execução

- Render offline em Blender/Cycles, câmera ortográfica, luz quente/fria e geometria real: cabanas, montanhas, ponte, caminho, iluminação e ornamento.
- Modelos de jogo reutilizados do [Kenney Holiday Kit](https://kenney.nl/assets/holiday-kit), licença CC0. Download do ZIP oficial apenas no build, com limites de tamanho e validação. Sem dependências externas durante reprodução.
- O cenário é renderizado a 3840 × 1620 e reamostrado para o mural de 7680 × 3240. Logo e textos são rasterizados separadamente na resolução de saída, com palavras inteiras entre as molduras.
- Painel superior 3840 × 2160; 12 painéis inferiores 1920 × 1080. Mantém o protocolo MIP3, o relógio comum e o controlador de carga.
- Parallax atmosférico em três planos independentes: aurora, névoa e neve. Os sprites usam coordenadas globais e velocidades/amplitudes distintas; a geometria da vila permanece pré-renderizada. Região de atualização: até 7% nos painéis superiores e uma faixa de 1/32 nos restantes.
- Transições: ease-in/ease-out de 1,35 s e fronteira com oito faixas alfa no player nativo; crossfade na prévia. O controlador reduz ou desativa efeitos se necessário.
- Referência técnica: [Godot 2D Parallax](https://docs.godotengine.org/en/stable/tutorials/2d/2d_parallax.html).

Não altera agendamento, indicadores ou acionamento. O mockup é referência visual, não um asset recortado. A aparência final depende do render real; CI e validação física necessários.
