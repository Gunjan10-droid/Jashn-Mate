export function giftStats(events, gifts, now = new Date().toISOString()) {
  const groups = new Map(events.filter((event) => event.giftRequired === true && event.status === "planned" && event.startsAt >= now)
    .map((event) => [event.id, []]));
  for (const gift of gifts) groups.get(gift.eventId ?? gift.festivalKey)?.push(gift);
  let required = 0;
  let purchased = 0;
  let planned = 0;
  for (const group of groups.values()) {
    required += Math.max(1, group.length);
    purchased += group.filter(({ status }) => status === "purchased" || status === "delivered").length;
    planned += group.filter(({ status }) => status !== "not-decided").length;
  }
  return { required, purchased, planned };
}
