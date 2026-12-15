
const TRON_ADDRESS_REGEX = /^T[1-9A-HJ-NP-Za-km-z]{33}$/;
const ETHEREUM_ADDRESS_REGEX = /^0x[0-9a-fA-F]{40}$/;

export type SupportedChain = "TRON" | "ETHEREUM";

export function validateWalletAddress(
  address: string,
  chain: SupportedChain,
): string | null {
  const value = address.trim();

  if (!value) {
    return "Please enter a wallet address.";
  }

  if (chain === "TRON") {
    if (ETHEREUM_ADDRESS_REGEX.test(value)) {
      return "This is an Ethereum address. Please use the Ethereum USDT checker.";
    }

    if (!TRON_ADDRESS_REGEX.test(value)) {
      return "Invalid TRON address format. Enter a valid 34-character TRON address.";
    }
  }

  if (chain === "ETHEREUM") {
    if (TRON_ADDRESS_REGEX.test(value)) {
      return "This is a TRON address. Please use the TRON USDT checker.";
    }

    if (!ETHEREUM_ADDRESS_REGEX.test(value)) {
      return "Invalid Ethereum address format. Enter a valid 0x-prefixed address.";
    }
  }

  return null;
}

function extractMessage(value: unknown): string | null {
  if (typeof value === "string") {
    return value;
  }

  if (Array.isArray(value)) {
    const messages = value
      .map(extractMessage)
      .filter((message): message is string => Boolean(message));

    return messages.length ? messages.join("; ") : null;
  }

  if (typeof value === "object" && value !== null) {
    const record = value as Record<string, unknown>;

    for (const key of ["message", "msg", "detail", "error"]) {
      const message = extractMessage(record[key]);

      if (message) {
        return message;
      }
    }
  }

  return null;
}

export function getApiErrorMessage(
  payload: unknown,
  fallback: string,
): string {
  return extractMessage(payload) ?? fallback;
}
