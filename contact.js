const header = document.querySelector("[data-header]");
const navToggle = document.querySelector("[data-nav-toggle]");
const navMenu = document.querySelector("[data-nav-menu]");
const langToggle = document.querySelector("[data-lang-toggle]");
const langCurrent = document.querySelector("[data-lang-current]");
const revealItems = document.querySelectorAll(".reveal");
const form = document.querySelector("[data-contact-form]");
const formStatus = document.querySelector("[data-form-status]");
const submitButton = form.querySelector('[type="submit"]');

const pageMeta = {
  fr: {
    title: "Moodnex | Contact & Session Stratégique",
    description:
      "Planifiez une session stratégique Moodnex pour discuter IA, data, automation et systèmes d'operational intelligence pour la croissance enterprise.",
    ogTitle: "Moodnex | Contact & Session Stratégique",
    ogDescription:
      "Réservez une session de consulting premium pour l'operational intelligence, l'automatisation des workflows et les systèmes IA.",
    navLabel: "Ouvrir la navigation",
    switchLabel: "Basculer vers l'anglais",
    errors: {
      fullName: "Le nom complet est requis.",
      companyName: "Le nom de l'entreprise est requis.",
      email: "Utilisez un email professionnel valide.",
      website: "Utilisez une URL valide commençant par https://",
      industry: "Sélectionnez une industrie.",
      locations: "Le nombre de sites doit être supérieur ou égal à 1.",
      challenge: "Le challenge principal est requis.",
      improvements: "Sélectionnez au moins un axe d'amélioration.",
      form: "Merci de compléter les champs requis avant de réserver la session.",
      sending: "Envoi de votre demande à Moodnex...",
      success: "Votre demande a été envoyée. Un email de confirmation vient d'être adressé au lead.",
      server: "L'envoi a échoué. Merci de réessayer ou de contacter contact@moodnex.ma.",
    },
  },
  en: {
    title: "Moodnex | Contact & Strategy Session",
    description:
      "Schedule a Moodnex strategy session to discuss AI, data, automation and operational intelligence systems for enterprise growth.",
    ogTitle: "Moodnex | Contact & Strategy Session",
    ogDescription:
      "Book a premium consulting session for operational intelligence, workflow automation and AI systems.",
    navLabel: "Open navigation",
    switchLabel: "Switch to French",
    errors: {
      fullName: "Full name is required.",
      companyName: "Company name is required.",
      email: "Use a valid professional email.",
      website: "Use a valid URL starting with https://",
      industry: "Select an industry.",
      locations: "Locations must be 1 or more.",
      challenge: "Main challenge is required.",
      improvements: "Select at least one improvement area.",
      form: "Please complete the required fields before booking the session.",
      sending: "Sending your request to Moodnex...",
      success: "Your request has been sent. A confirmation email has been sent to the lead.",
      server: "The request could not be sent. Please try again or contact contact@moodnex.ma.",
    },
  },
};

const setHeaderState = () => {
  header.classList.toggle("is-scrolled", window.scrollY > 12);
};

const closeNavigation = () => {
  document.body.classList.remove("nav-open");
  navMenu.classList.remove("is-open");
  navToggle.setAttribute("aria-expanded", "false");
};

const setMetaContent = (selector, value) => {
  const node = document.querySelector(selector);
  if (node) node.setAttribute("content", value);
};

const getStoredLanguage = () => {
  try {
    return localStorage.getItem("moodnex-contact-language");
  } catch {
    return null;
  }
};

const storeLanguage = (lang) => {
  try {
    localStorage.setItem("moodnex-contact-language", lang);
  } catch {
    // Some preview contexts block localStorage; the switch still works for the current page view.
  }
};

const getCurrentLanguage = () => (document.documentElement.lang === "en" ? "en" : "fr");

const setLanguage = (lang) => {
  const safeLang = lang === "en" ? "en" : "fr";

  document.documentElement.lang = safeLang;
  document.title = pageMeta[safeLang].title;
  setMetaContent('meta[name="description"]', pageMeta[safeLang].description);
  setMetaContent('meta[property="og:title"]', pageMeta[safeLang].ogTitle);
  setMetaContent('meta[property="og:description"]', pageMeta[safeLang].ogDescription);
  navToggle.setAttribute("aria-label", pageMeta[safeLang].navLabel);
  langToggle.setAttribute("aria-label", pageMeta[safeLang].switchLabel);
  langCurrent.textContent = safeLang.toUpperCase();

  document.querySelectorAll("[data-fr][data-en]").forEach((node) => {
    node.innerHTML = node.dataset[safeLang];
  });

  storeLanguage(safeLang);
};

navToggle.addEventListener("click", () => {
  const isOpen = navToggle.getAttribute("aria-expanded") === "true";
  document.body.classList.toggle("nav-open", !isOpen);
  navMenu.classList.toggle("is-open", !isOpen);
  navToggle.setAttribute("aria-expanded", String(!isOpen));
});

navMenu.querySelectorAll("a").forEach((link) => {
  link.addEventListener("click", closeNavigation);
});

const setFieldError = (name, message) => {
  const field = form.querySelector(`[name="${name}"]`)?.closest(".field") || form.querySelector(`[data-error-for="${name}"]`)?.parentElement;
  const error = form.querySelector(`[data-error-for="${name}"]`);

  if (field) field.classList.toggle("is-invalid", Boolean(message));
  if (error) error.textContent = message;
};

const getFormData = () => {
  const data = new FormData(form);
  return {
    fullName: data.get("fullName")?.trim(),
    companyName: data.get("companyName")?.trim(),
    email: data.get("email")?.trim(),
    website: data.get("website")?.trim(),
    industry: data.get("industry"),
    locations: data.get("locations")?.trim(),
    challenge: data.get("challenge")?.trim(),
    improvements: data.getAll("improvements"),
  };
};

const isEmail = (value) => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);

const isUrl = (value) => {
  if (!value) return true;
  try {
    const url = new URL(value);
    return ["http:", "https:"].includes(url.protocol);
  } catch {
    return false;
  }
};

const validateForm = (values) => {
  let isValid = true;
  const copy = pageMeta[getCurrentLanguage()].errors;
  const errors = {
    fullName: values.fullName ? "" : copy.fullName,
    companyName: values.companyName ? "" : copy.companyName,
    email: isEmail(values.email || "") ? "" : copy.email,
    website: isUrl(values.website || "") ? "" : copy.website,
    industry: values.industry ? "" : copy.industry,
    locations: values.locations && Number(values.locations) < 1 ? copy.locations : "",
    challenge: values.challenge ? "" : copy.challenge,
    improvements: values.improvements.length ? "" : copy.improvements,
  };

  Object.entries(errors).forEach(([name, message]) => {
    setFieldError(name, message);
    if (message) isValid = false;
  });

  return isValid;
};

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = getFormData();
  const copy = pageMeta[getCurrentLanguage()].errors;

  formStatus.className = "form-note";

  if (!validateForm(values)) {
    formStatus.textContent = copy.form;
    formStatus.classList.add("is-error");
    return;
  }

  submitButton.disabled = true;
  submitButton.textContent = getCurrentLanguage() === "fr" ? "Envoi..." : "Sending...";
  formStatus.textContent = copy.sending;

  try {
    const response = await fetch("/api/contact", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ...values,
        language: getCurrentLanguage(),
      }),
    });

    const result = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(result.error || "Request failed");
    }

    form.reset();
    formStatus.textContent = copy.success;
    formStatus.classList.add("is-success");
  } catch (error) {
    formStatus.textContent = copy.server;
    formStatus.classList.add("is-error");
  } finally {
    submitButton.disabled = false;
    submitButton.textContent =
      getCurrentLanguage() === "fr" ? "Réserver la session stratégique" : "Book Strategy Session";
  }
});

langToggle.addEventListener("click", () => {
  const currentLang = getCurrentLanguage();
  setLanguage(currentLang === "fr" ? "en" : "fr");
});

window.addEventListener("scroll", setHeaderState, { passive: true });
setHeaderState();
setLanguage(getStoredLanguage() || "fr");

const revealObserver = new IntersectionObserver(
  (entries) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("is-visible");
        revealObserver.unobserve(entry.target);
      }
    });
  },
  { threshold: 0.16, rootMargin: "0px 0px -40px 0px" }
);

revealItems.forEach((item) => revealObserver.observe(item));
