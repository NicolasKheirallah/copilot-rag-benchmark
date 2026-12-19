import { Button } from "@fluentui/react-components";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, formatApiError } from "../api/client";
import { InlineNotice } from "./ui";

export function SeedDemoAction() {
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: () => api.createDemoDataset(),
    onSuccess: async () => {
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: ["overview"] }),
        queryClient.invalidateQueries({ queryKey: ["datasets"] }),
      ]);
    },
  });
  return (
    <>
      <Button
        appearance="primary"
        disabled={mutation.isPending}
        onClick={() => mutation.mutate()}
      >
        {mutation.isPending ? "Loading synthetic demo…" : "Load synthetic demo dataset"}
      </Button>
      {mutation.isError ? (
        <InlineNotice intent="error" title="Could not load the synthetic demo">
          {formatApiError(mutation.error)}
        </InlineNotice>
      ) : null}
    </>
  );
}
