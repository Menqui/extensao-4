import {
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { http, HttpResponse } from "msw/http";
import { servidor } from "../src/mocks/servidor";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import ListaQuestoes from "../src/components/questoes/ListaQuestoes";
import { questoesMock } from "../src/mocks/fixtures/questoes";

function prepararQuestao() {
  const questao = questoesMock.find((item) => item.id === 1);

  if (!questao) {
    throw new Error("A questão de teste com ID 1 não foi encontrada.");
  }

  const cliente = new QueryClient({
    defaultOptions: {
      queries: {
        retry: false,
        gcTime: Infinity,
      },
      mutations: {
        retry: false,
        gcTime: Infinity,
      },
    },
  });

  render(
    <QueryClientProvider client={cliente}>
      <ListaQuestoes questoes={[questao]} />
    </QueryClientProvider>,
  );

  return userEvent.setup();
}

describe("Cartão da questão", () => {

  it("exibe o carregamento e a resolução simulada", async () => {
    servidor.use(
      http.get(
        "/api/v1/questoes/:id/resolucao",
        async () => {
          await new Promise((resolver) =>
            setTimeout(resolver, 100),
          );

          return HttpResponse.json({
            texto_md: "## Resolução simulada",
            origem: "Teste automatizado",
            selo: "Conteúdo de teste",
          });
        },
      ),
    );

    const usuario = prepararQuestao();

    await usuario.click(
      screen.getByRole("button", {
        name: /^Ver resolução comentada$/i,
      }),
    );

    expect(screen.getByRole("status")).toHaveTextContent(
      /Carregando resolução comentada/i,
    );

    expect(
      await screen.findByRole("heading", {
        name: "Resolução simulada",
      }),
    ).toBeInTheDocument();

    expect(
      screen.getByText("Conteúdo de teste"),
    ).toBeInTheDocument();
  });

  it("permite tentar novamente após erro ao carregar a resolução", async () => {
    let tentativas = 0;

    servidor.use(
      http.get(
        "/api/v1/questoes/:id/resolucao",
        () => {
          tentativas += 1;

          if (tentativas === 1) {
            return HttpResponse.json(
              {
                erro: {
                  codigo: "INDISPONIVEL",
                  mensagem: "Serviço temporariamente indisponível.",
                  detalhes: null,
                },
              },
              { status: 503 },
            );
          }

          return HttpResponse.json({
            texto_md: "## Resolução carregada",
            origem: "Teste automatizado",
            selo: "Conteúdo de teste",
          });
        },
      ),
    );

    const usuario = prepararQuestao();

    await usuario.click(
      screen.getByRole("button", {
        name: /^Ver resolução comentada$/i,
      }),
    );

    expect(
      await screen.findByText(
        /Não foi possível carregar a resolução comentada/i,
      ),
    ).toBeInTheDocument();

    await usuario.click(
      screen.getByRole("button", {
        name: /^Tentar novamente$/i,
      }),
    );

    expect(
      await screen.findByRole("heading", {
        name: "Resolução carregada",
      }),
    ).toBeInTheDocument();

    expect(tentativas).toBe(2);
  });

  it("informa quando a resolução comentada ainda não está disponível", async () => {
    const usuario = prepararQuestao();

    await usuario.click(
      screen.getByRole("button", {
        name: /^Ver resolução comentada$/i,
      }),
    );

    expect(
      await screen.findByText(
        /A resolução comentada ainda não está disponível/i,
      ),
    ).toBeInTheDocument();

    const botaoOcultar = screen.getByRole("button", {
      name: /^Ocultar resolução comentada$/i,
    });

    expect(botaoOcultar).toHaveAttribute(
      "aria-expanded",
      "true",
    );

    await usuario.click(botaoOcultar);

    expect(
      screen.queryByText(
        /A resolução comentada ainda não está disponível/i,
      ),
    ).not.toBeInTheDocument();
  });

  it("permite responder corretamente e tentar novamente", async () => {
    const usuario = prepararQuestao();

    expect(
      screen.getByRole("button", { name: /^Responder$/i }),
    ).toBeDisabled();

    await usuario.click(
      screen.getByRole("radio", { name: /^Alternativa B\b/i })
    );

    await usuario.click(
      screen.getByRole("button", { name: /^Responder$/i }),
    );

    expect(
      await screen.findByText(/Você acertou/i),
    ).toBeInTheDocument();

    for (const alternativa of screen.getAllByRole("radio")) {
      expect(alternativa).toBeDisabled();
    }

    await usuario.click(
      screen.getByRole("button", { name: /^Tentar novamente$/i }),
    );

    for (const alternativa of screen.getAllByRole("radio")) {
      expect(alternativa).toBeEnabled();
      expect(alternativa).not.toBeChecked();
    }

    expect(
      screen.getByRole("button", { name: /^Responder$/i }),
    ).toBeDisabled();
  });

  it("informa o erro e apresenta a resposta correta", async () => {
    const usuario = prepararQuestao();

    await usuario.click(
      screen.getByRole("radio", { name: /^Alternativa A\b/i })
    );

    await usuario.click(
      screen.getByRole("button", { name: /^Responder$/i }),
    );

    const feedback = await screen.findByText(/Você errou/i);

    expect(feedback).toHaveTextContent(/resposta correta.*B/i);

    expect(
      screen.getByRole("radio", { name: /^Alternativa A\b/i })
    ).toBeChecked();
  });

  it("consulta o gabarito sem selecionar uma alternativa", async () => {
    const usuario = prepararQuestao();

    await usuario.click(
      screen.getByRole("button", { name: /^Ver gabarito$/i }),
    );

    expect(
      await screen.findByText(/Gabarito: alternativa B/i),
    ).toBeInTheDocument();

    for (const alternativa of screen.getAllByRole("radio")) {
      expect(alternativa).toBeDisabled();
    }

    expect(
      screen.queryByText(/Você acertou/i),
    ).not.toBeInTheDocument();
  });
});