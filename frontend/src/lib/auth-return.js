export function safeReturn(value) {
  return typeof value === "string" && /^\/dashboard(?:\/[A-Za-z0-9._~/-]*)?(?:\?[^\r\n\\#]*)?$/.test(value)
    && !value.includes("//") && !value.split(/[/?]/).some((part) => part === ".." || part === ".")
    ? value : "/dashboard";
}
