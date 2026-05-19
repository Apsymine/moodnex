const RESEND_ENDPOINT = "https://api.resend.com/emails";

const defaultRecipient = "contact@moodnex.ma";
const defaultFrom = "Moodnex <contact@moodnex.ma>";

const labels = {
  fr: {
    adminSubject: "Nouvelle demande de session stratégique Moodnex",
    leadSubject: "Confirmation de votre demande Moodnex",
    intro:
      "Une nouvelle demande de session stratégique a été soumise depuis le site Moodnex.",
    confirmation:
      "Merci pour votre demande. L'équipe Moodnex a bien reçu votre demande de session stratégique et reviendra vers vous rapidement.",
    missing: "Champs requis manquants.",
    invalidEmail: "Email invalide.",
    invalidWebsite: "URL du site invalide.",
    server: "Impossible d'envoyer la demande.",
  },
  en: {
    adminSubject: "New Moodnex Strategy Session Request",
    leadSubject: "Confirmation of your Moodnex request",
    intro: "A new strategy session request was submitted from the Moodnex website.",
    confirmation:
      "Thank you for your request. The Moodnex team has received your strategy session request and will get back to you shortly.",
    missing: "Missing required fields.",
    invalidEmail: "Invalid email.",
    invalidWebsite: "Invalid website URL.",
    server: "Unable to send the request.",
  },
};

const escapeHtml = (value = "") =>
  String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");

const isEmail = (value = "") => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);

const isUrl = (value = "") => {
  if (!value) return true;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol);
  } catch {
    return false;
  }
};

const normalizePayload = (body) => ({
  fullName: String(body.fullName || "").trim(),
  companyName: String(body.companyName || "").trim(),
  email: String(body.email || "").trim(),
  website: String(body.website || "").trim(),
  industry: String(body.industry || "").trim(),
  locations: String(body.locations || "").trim(),
  challenge: String(body.challenge || "").trim(),
  improvements: Array.isArray(body.improvements) ? body.improvements.map(String) : [],
  language: body.language === "en" ? "en" : "fr",
});

const validatePayload = (payload) => {
  const copy = labels[payload.language];

  if (
    !payload.fullName ||
    !payload.companyName ||
    !payload.email ||
    !payload.industry ||
    !payload.challenge ||
    !payload.improvements.length
  ) {
    return copy.missing;
  }

  if (!isEmail(payload.email)) return copy.invalidEmail;
  if (!isUrl(payload.website)) return copy.invalidWebsite;

  return "";
};

const buildRows = (payload) => [
  ["Full Name", payload.fullName],
  ["Company Name", payload.companyName],
  ["Professional Email", payload.email],
  ["Website", payload.website || "Not provided"],
  ["Industry", payload.industry],
  ["Number of Locations", payload.locations || "Not provided"],
  ["Improvement Areas", payload.improvements.join(", ")],
  ["Main Challenge", payload.challenge],
];

const buildTextEmail = (title, intro, payload) => {
  const rows = buildRows(payload)
    .map(([label, value]) => `${label}: ${value}`)
    .join("\n");

  return [title, "", intro, "", rows].join("\n");
};

const buildHtmlEmail = (title, intro, payload) => {
  const rows = buildRows(payload)
    .map(
      ([label, value]) => `
        <tr>
          <td style="padding:10px 12px;color:#A1A1AA;border-bottom:1px solid #242424;width:180px;">${escapeHtml(label)}</td>
          <td style="padding:10px 12px;color:#FFFFFF;border-bottom:1px solid #242424;">${escapeHtml(value)}</td>
        </tr>
      `
    )
    .join("");

  return `
    <div style="margin:0;padding:28px;background:#0A0A0A;color:#FFFFFF;font-family:Inter,Arial,sans-serif;">
      <div style="max-width:680px;margin:0 auto;border:1px solid rgba(255,255,255,.08);border-radius:8px;background:#111111;overflow:hidden;">
        <div style="padding:24px;border-bottom:1px solid rgba(255,255,255,.08);">
          <p style="margin:0 0 10px;color:#93C5FD;font-size:12px;font-weight:700;text-transform:uppercase;">Moodnex</p>
          <h1 style="margin:0;font-size:24px;line-height:1.2;">${escapeHtml(title)}</h1>
          <p style="margin:14px 0 0;color:#A1A1AA;line-height:1.6;">${escapeHtml(intro)}</p>
        </div>
        <table style="width:100%;border-collapse:collapse;">${rows}</table>
      </div>
    </div>
  `;
};

const sendEmail = async ({ apiKey, from, to, subject, html, text, replyTo }) => {
  const response = await fetch(RESEND_ENDPOINT, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      from,
      to,
      subject,
      html,
      text,
      reply_to: replyTo,
    }),
  });

  if (!response.ok) {
    const errorText = await response.text();
    throw new Error(errorText || "Resend request failed");
  }

  return response.json();
};

module.exports = async function handler(request, response) {
  if (request.method !== "POST") {
    response.setHeader("Allow", "POST");
    return response.status(405).json({ error: "Method not allowed" });
  }

  const apiKey = process.env.RESEND_API_KEY;
  const to = process.env.CONTACT_TO || defaultRecipient;
  const from = process.env.EMAIL_FROM || defaultFrom;

  if (!apiKey) {
    return response.status(500).json({ error: "RESEND_API_KEY is not configured." });
  }

  try {
    const payload = normalizePayload(request.body || {});
    const copy = labels[payload.language];
    const validationError = validatePayload(payload);

    if (validationError) {
      return response.status(400).json({ error: validationError });
    }

    await sendEmail({
      apiKey,
      from,
      to,
      subject: `${copy.adminSubject} — ${payload.companyName}`,
      html: buildHtmlEmail(copy.adminSubject, copy.intro, payload),
      text: buildTextEmail(copy.adminSubject, copy.intro, payload),
      replyTo: payload.email,
    });

    await sendEmail({
      apiKey,
      from,
      to: payload.email,
      subject: copy.leadSubject,
      html: buildHtmlEmail(copy.leadSubject, copy.confirmation, payload),
      text: buildTextEmail(copy.leadSubject, copy.confirmation, payload),
      replyTo: to,
    });

    return response.status(200).json({ ok: true });
  } catch (error) {
    return response.status(500).json({ error: labels.fr.server });
  }
};
