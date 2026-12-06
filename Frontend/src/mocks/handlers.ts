import { http, HttpResponse } from "msw/http";

import { filtrosMock } from "./fixtures/filtros";
import { handlersRespostas } from "./handlersRespostas";
import { processarQuestoesMock } from "./processarQuestoes";
import { simularErroMock } from "./simularErro";

const base = (
  import.meta.env.VITE_API_BASE_URL?.trim() || "/api/v1"
).replace(/\/+$/, "");

export const handlers = [
  http.get(`${base}/meta/filtros`, () => {
    const erro = simularErroMock("filtros");

    if (erro) {
      return erro;
    }

    return HttpResponse.json(filtrosMock);
  }),

  http.post(`${base}/questoes`, async ({ request }) => {
  const erro = simularErroMock("questoes");

  if (erro) {
    return erro;
  }

  const filtros = await request.json().catch(() => null);

  if (
    !filtros ||
    typeof filtros !== "object" ||
    Array.isArray(filtros)
  ) {
    return HttpResponse.json(
      {
        erro: {
          codigo: "PARAMETRO_INVALIDO",
          mensagem: "O corpo da requisição deve ser um objeto JSON.",
          detalhes: null,
        },
      },
      { status: 422 },
    );
  }

  const resultado = processarQuestoesMock(
    filtros as Record<string, unknown>,
  );

  if (!resultado.ok) {
    return HttpResponse.json(
      {
        erro: {
          codigo: "PARAMETRO_INVALIDO",
          mensagem: resultado.mensagem,
          detalhes: null,
        },
      },
      { status: 422 },
    );
  }

  return HttpResponse.json(resultado.dados);
}),

  ...handlersRespostas,
];