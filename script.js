const header = document.querySelector("[data-header]");
const navToggle = document.querySelector("[data-nav-toggle]");
const navMenu = document.querySelector("[data-nav-menu]");
const langToggle = document.querySelector("[data-lang-toggle]");
const langCurrent = document.querySelector("[data-lang-current]");
const revealItems = document.querySelectorAll(".reveal");

const pageMeta = {
  fr: {
    title: "Moodnex | IA, Data, Automation & Growth Intelligence",
    description:
      "Moodnex conçoit des systèmes d'IA, data, automation, SEO intelligence et marketing automation pour les opérations enterprise et l'infrastructure de croissance.",
    ogTitle: "Moodnex | Systèmes d'Operational & Growth Intelligence",
    ogDescription:
      "Systèmes d'IA pour l'operational intelligence, le marketing automation, la SEO intelligence et l'infrastructure de croissance enterprise.",
    navLabel: "Ouvrir la navigation",
    switchLabel: "Basculer vers l'anglais",
  },
  en: {
    title: "Moodnex | AI, Data, Automation & Growth Intelligence",
    description:
      "Moodnex designs AI, data, automation, SEO intelligence and marketing automation systems for enterprise operations and growth infrastructure.",
    ogTitle: "Moodnex | Operational & Growth Intelligence Systems",
    ogDescription:
      "AI systems for operational intelligence, marketing automation, SEO intelligence and enterprise growth infrastructure.",
    navLabel: "Open navigation",
    switchLabel: "Switch to French",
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
    return localStorage.getItem("moodnex-language");
  } catch {
    return null;
  }
};

const storeLanguage = (lang) => {
  try {
    localStorage.setItem("moodnex-language", lang);
  } catch {
    // Some preview contexts block localStorage; the switch still works for the current page view.
  }
};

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

langToggle.addEventListener("click", () => {
  const currentLang = document.documentElement.lang === "en" ? "en" : "fr";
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
