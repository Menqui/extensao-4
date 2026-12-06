import type { components } from "./tipos-gerados";

export type FiltrosDisponiveis =
  components["schemas"]["FiltrosResposta"];

export type Questao = Omit<
  components["schemas"]["QuestaoResposta"],
  "fonte_url"
> & {
  fonte_url?: string | null;
};

export type ListaQuestoes = Omit<
  components["schemas"]["ListaQuestoesResposta"],
  "itens"
> & {
  itens: Questao[];
};

export type MidiaQuestao =
  components["schemas"]["MidiaResposta"];

export type Alternativa =
  components["schemas"]["ResponderEntrada"]["alternativa"];

export type PedidoResposta =
  components["schemas"]["ResponderEntrada"];

export type ResultadoResposta =
  components["schemas"]["ResponderResposta"];

export type Gabarito =
  components["schemas"]["GabaritoResposta"];

export type ErroApi =
  components["schemas"]["ErroResposta"];

export type ParametrosListaQuestoes = Partial<
  components["schemas"]["ListaQuestoesEntrada"]
>;