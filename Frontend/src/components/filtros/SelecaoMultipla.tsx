import Autocomplete from "@mui/material/Autocomplete";
import TextField from "@mui/material/TextField";

export interface OpcaoSelecao {
  id: string;
  nome: string;
}

interface SelecaoMultiplaProps {
  rotulo: string;
  opcoes: OpcaoSelecao[];
  valores: string[];
  onChange: (valores: string[]) => void;
  desabilitada?: boolean;
  carregando?: boolean;
}

export default function SelecaoMultipla({
  rotulo,
  opcoes,
  valores,
  onChange,
  desabilitada = false,
  carregando = false,
}: SelecaoMultiplaProps) {
  const selecionadas = opcoes.filter(
    (opcao) => valores.includes(opcao.id),
  );

  return (
    <Autocomplete<OpcaoSelecao, true, false, false>
      multiple
      fullWidth
      
      disablePortal
      disableCloseOnSelect
      filterSelectedOptions
      options={opcoes}
      value={selecionadas}
      disabled={desabilitada}
      loading={carregando}
      getOptionLabel={(opcao) => opcao.nome}
      getOptionKey={(opcao) => opcao.id}
      isOptionEqualToValue={(opcao, valor) =>
        opcao.id === valor.id
      }
      onChange={(_, novasOpcoes) => {
        onChange(
          novasOpcoes.map((opcao) => opcao.id),
        );
      }}
      loadingText="Carregando opções…"
      noOptionsText="Nenhuma opção encontrada"
      clearText="Limpar seleção"
      openText="Abrir opções"
      closeText="Fechar opções"
      renderInput={(parametros) => (
        <TextField
          {...parametros}
          label={rotulo}
          placeholder={
            selecionadas.length === 0
              ? "Selecione ou digite para buscar"
              : undefined
          }
        />
      )}
     sx={{
  width: "100%",
  minWidth: 0,

  "& .MuiAutocomplete-inputRoot": {
    minWidth: 0,
    flexWrap: "wrap",
    pr: "48px !important",
  },

  "& .MuiAutocomplete-tag": {
    maxWidth: "calc(100% - 48px)",
    minWidth: 0,
    minHeight: 36,
  },

  "& .MuiChip-label": {
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap",
  },

  "& .MuiChip-deleteIcon": {
    width: 28,
    height: 28,
    p: 0,
    m: "0 4px 0 0",
    flexShrink: 0,
  },

  "& .MuiAutocomplete-endAdornment": {
    right: 4,
    display: "flex",
    alignItems: "center",
  },

  "& .MuiAutocomplete-popupIndicator": {
    width: 40,
    height: 40,
    flexShrink: 0,
  },
}}
    />
  );
}