export const UI_STRINGS = {
  en: {
    mapTab: "Map",
    summaryTab: "Summary",
    simulatorTab: "Simulator",
    archiveTab: "Archive",
    disclaimer: "Research prototype. Not an official warning system. Follow IMD/NDMA/district alerts.",
    aboutBtn: "How this was trained & limits",
    feedbackBtn: "Feedback",
    langToggleLabel: "Switch language to Tamil",
    langBadge: "EN",
  },
  ta: {
    mapTab: "வரைபடம்",
    summaryTab: "சுருக்கம்",
    simulatorTab: "மாதிரி",
    archiveTab: "காப்பகம்",
    disclaimer: "ஆய்வு முன்மாதிரி. அதிகாரப்பூர்வ எச்சரிக்கை அமைப்பு அல்ல. IMD/NDMA அறிவிப்புகளைப் பின்பற்றவும்.",
    aboutBtn: "பயிற்சி & வரம்புகள்",
    feedbackBtn: "கருத்து",
    langToggleLabel: "Switch language to English",
    langBadge: "தமிழ்",
  },
};

export function t(lang, key) {
  const dict = UI_STRINGS[lang] || UI_STRINGS.en;
  return dict[key] || UI_STRINGS.en[key] || key;
}

export function getInitialLang() {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      const saved = window.localStorage.getItem("hydramind_lang");
      if (saved === "en" || saved === "ta") return saved;
    }
  } catch {}
  return "en";
}

export function saveLang(lang) {
  try {
    if (typeof window !== "undefined" && window.localStorage) {
      window.localStorage.setItem("hydramind_lang", lang);
    }
  } catch {}
}
