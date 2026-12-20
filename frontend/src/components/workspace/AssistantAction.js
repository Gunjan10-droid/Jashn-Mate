import Button from "@/components/ui/Button";

export default function AssistantAction({ kind, target, eventId, festival }) {
  const params = new URLSearchParams({ kind });
  if (kind === "festival") {
    const [festival, year] = target.split(":");
    params.set("festivalId", festival);
    params.set("year", year);
  } else if (festival) {
    params.set("festivalId", festival.festivalId);
    params.set("year", festival.year);
    if (target !== festival.id) params.set("giftId", target);
  } else {
    params.set("eventId", eventId ?? target);
    if (kind === "gift" && target !== eventId) params.set("giftId", target);
  }
  return <Button href={"/dashboard/assistant?" + params} variant="primary">{kind === "gift" ? "Plan gifts with AI" : "Plan with AI"}</Button>;
}
