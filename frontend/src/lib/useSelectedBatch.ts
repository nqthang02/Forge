import { useMemo } from "react";
import { useSearchParams } from "react-router-dom";
import { useBatches } from "../api/hooks";
import type { Status } from "../api/types";
import { reached } from "../labels";

/** Batch đang chọn qua `?batch=` trong các batch đã tới mốc `min`; mặc định batch mới nhất đủ điều kiện. */
export function useSelectedBatch(min: Status) {
  const query = useBatches();
  const [params, setParams] = useSearchParams();
  const eligible = useMemo(() => query.data?.filter((b) => reached(b.status, min)) ?? [], [query.data, min]);
  const requested = Number(params.get("batch"));
  const selected = eligible.find((b) => b.id === requested) ?? eligible[0];
  const select = (id: number) => setParams({ batch: String(id) });
  return { query, eligible, selected, select };
}
