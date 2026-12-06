import { requisicao } from "./cliente";

import type {
  Alternativa,
  Gabarito,
  ListaQuestoes,
  ParametrosListaQuestoes,
  PedidoResposta,
  Questao,
  ResultadoResposta,
} from "./tipos";


export interface ResolucaoQuestao {
  texto_md: string;
  origem: string;
  selo: string;
}

export function obterResolucao(
  id: number,
  sinal?: AbortSignal,
): Promise<ResolucaoQuestao> {
  return requisicao<ResolucaoQuestao>(
    `/questoes/${id}/resolucao`,
    { signal: sinal },
  );
}

export function listarQuestoes(
  parametros: ParametrosListaQuestoes = {},
  sinal?: AbortSignal,
): Promise<ListaQuestoes> {
  const corpo = Object.fromEntries(
    Object.entries(parametros).filter(
      ([, valor]) =>
        valor !== undefined &&
        valor !== null &&
        (!Array.isArray(valor) || valor.length > 0),
    ),
  );

  return requisicao<ListaQuestoes>("/questoes", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(corpo),
    signal: sinal,
  });
}

export function obterQuestao(
  id: number,
  sinal?: AbortSignal,
): Promise<Questao> {
  return requisicao<Questao>(
    `/questoes/${id}`,
    { signal: sinal },
  );
}
export function responderQuestao(
  id: number,
  alternativa: Alternativa,
  sinal?: AbortSignal,
): Promise<ResultadoResposta> {
  const pedido: PedidoResposta = {
    alternativa,
  };

  return requisicao<ResultadoResposta>(
    `/questoes/${id}/responder`,
    {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(pedido),
      signal: sinal,
    },
  );
}

export function obterGabarito(
  id: number,
  sinal?: AbortSignal,
): Promise<Gabarito> {
  return requisicao<Gabarito>(
    `/questoes/${id}/gabarito`,
    { signal: sinal },
  );
}