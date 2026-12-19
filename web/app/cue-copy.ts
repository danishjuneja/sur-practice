import type { Cue } from "./studio-model";

export type CueLanguage = "en" | "hi";

const initial = {
  en: { title: "Sing a phrase", detail: "Listen to the reference, then record or upload your own rendition." },
  hi: { title: "एक पंक्ति गाएँ", detail: "पहले गाने का नमूना सुनें, फिर अपनी आवाज़ रिकॉर्ड करें या रिकॉर्डिंग अपलोड करें।" },
};

const translations: Record<string, [title: string, detail?: string]> = {
  recording: ["साफ़ आवाज़ में फिर रिकॉर्ड करें", "माइक के थोड़ा पास आकर पंक्ति फिर गाएँ।"],
  repeat: ["आपने यह पंक्ति किस बार गाई?", "दोहराए गए हिस्से सुनें और वह हिस्सा चुनें जो आपने गाया था।"],
  unplaced: ["यह पंक्ति गाने में नहीं मिली", "गाने का नमूना सुनें और इस बार पंक्ति के पहले और बाद के कुछ शब्द भी गाएँ।"],
  include: ["निशान वाला हिस्सा भी गाएँ", "पिछली कसरत जाँची नहीं जा सकी। निशान वाला हिस्सा गाएँ और उसके पहले और बाद के कुछ शब्द भी जोड़ें।"],
  connect: ["इसे अगली पंक्ति से जोड़ें", "यह हिस्सा सही आया। अब लंबी पंक्ति अपनी गति से गाएँ।"],
  continue: ["पंक्ति आगे तक गाएँ", "अपनी गति बनाए रखें और इस हिस्से को बाकी पंक्ति से जोड़ें।"],
  match: ["निशान वाला सुर मिलाएँ"],
  lower: ["सुर थोड़ा नीचे लें"],
  higher: ["सुर थोड़ा ऊपर लें"],
  rise: ["सुर को ऊपर ले जाएँ"],
  fall: ["सुर को नीचे ले जाएँ"],
  spacing: ["पंक्तियों के बीच का अंतर सुनें"],
};

const drills: Record<string, string> = {
  "pitch-0": "निशान वाला सुर सुनें। एक बार उसे गुनगुनाएँ, फिर उसी सुर में शब्द गाएँ।",
  "pitch-1": "निशान वाले सुर से ठीक पहले रुकें। उस सुर को खुली आवाज़ में गाएँ, फिर उससे पहले वाला शब्द जोड़ें।",
  "transition-0": "एक सुर से दूसरे सुर तक गुनगुनाएँ, फिर उसी तरह शब्दों के साथ गाएँ।",
  "transition-1": "दोनों सुर अलग-अलग गाएँ। फिर उन्हें एक ही साँस में जोड़ें।",
  "rhythm-0": "पंक्ति गाते समय अपनी ताल पर थपकी दें। सुनें कि अगली पंक्ति कहाँ शुरू होती है।",
  "rhythm-1": "नमूने की लय में शब्द बोलें, फिर उन्हें अपनी गति से गाएँ।",
};

const progressCopy: Record<string, string> = {
  reached: "आपने सही सुर पकड़ लिया।",
  moved: "आपने एक सुर से दूसरे सुर तक सही बदलाव किया।",
  closer: "आप सही सुर के और पास हैं। इसी तरह सुर लें।",
};

export function cueCopy(cue: Cue | undefined, language: CueLanguage) {
  if (!cue) return { ...initial[language], language, progress: undefined };
  if (language === "hi") {
    const translation = cue.cue_id && translations[cue.cue_id];
    const detail = translation && (translation[1] ?? (cue.drill_id && drills[cue.drill_id]));
    const progress = cue.progress_id && progressCopy[cue.progress_id];
    if (translation && detail && (!cue.progress || progress)) {
      return { title: translation[0], detail, progress, language };
    }
  }
  return { title: cue.title, detail: cue.detail, progress: cue.progress, language: "en" as const };
}
