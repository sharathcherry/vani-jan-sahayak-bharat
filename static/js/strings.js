// Localized UI strings keyed by BCP-47 language code.
// Ship en-IN, hi-IN, and te-IN; other 9 supported Indian languages fall back to en-IN.

export const LANGUAGES = [
  { code: "en-IN", native: "Indian English", english: "English" },
  { code: "hi-IN", native: "हिन्दी", english: "Hindi" },
  { code: "te-IN", native: "తెలుగు", english: "Telugu" },
  { code: "ta-IN", native: "தமிழ்", english: "Tamil" },
  { code: "kn-IN", native: "ಕನ್ನಡ", english: "Kannada" },
  { code: "ml-IN", native: "മലയാളം", english: "Malayalam" },
  { code: "mr-IN", native: "मराठी", english: "Marathi" },
  { code: "bn-IN", native: "বাংলা", english: "Bengali" },
  { code: "gu-IN", native: "ગુજરાતી", english: "Gujarati" },
  { code: "pa-IN", native: "ਪੰਜਾਬੀ", english: "Punjabi" },
  { code: "or-IN", native: "ଓଡ଼ିଆ", english: "Odia" },
  { code: "as-IN", native: "অসমীয়া", english: "Assamese" },
];

export const STRINGS = {
  "en-IN": {
    autoDetect: "Auto-detect",
    autoDetectDesc: "Speak in any language",
    langButtonLabel: "Choose language",
    about: "About",
    newChat: "New chat",
    heroTitle: "Speak naturally.\nFind schemes you qualify for.",
    heroSub: "Ask in your own language. Vani checks official rules and answers aloud.",
    tapToSpeak: "Tap to speak",
    startRecording: "Start recording",
    stopRecording: "Stop recording",
    listeningLabel: "Listening… tap to stop",
    processingLabel: "Understanding…",
    inputPlaceholder: "or type your question",
    sendQuestion: "Send question",
    enterToSend: "Enter to send",
    trySample: "Try a sample",
    playSample: "Play sample",
    footerNote: "Scheme details can change. Please confirm at your local office before applying.",
    detectedTag: "detected",
    selectedTag: "selected",
    editQuestion: "Edit",
    wrongLanguage: "Wrong language?",
    offlineAnswerTag: "Offline summary",
    playAnswer: "Play answer",
    pauseAnswer: "Pause answer",
    replayAnswer: "Replay",
    seekAudio: "Audio progress",
    playbackSpeed: "Playback speed",
    browserSpeech: "Spoken via device voice",
    schemesHeading: "Schemes for you",
    showMore: "Show {n} more",
    centralBadge: "Central",
    strongMatch: "Strong match",
    possibleMatch: "Possible match",
    whyMatch: "Why",
    docsTitle: "Documents you need",
    showAllDocs: "Show {n} more documents",
    hideExtraDocs: "Show fewer documents",
    applyStepsTitle: "How to apply",
    applyOfficial: "Apply on official site",
    sourceLabel: "Source",
    helpfulPrompt: "Was this helpful?",
    helpfulYes: "Helpful",
    helpfulNo: "Not helpful",
    helpfulThanks: "Thanks for your feedback.",
    understoodAs: "Understood as",
    understoodState: "State",
    understoodCategory: "Category",
    understoodFocus: "Focus",
    clearFilter: "Clear {label}",
    shareWhatsApp: "Share on WhatsApp",
    printChecklist: "Print checklist",
    micBlockedText: "Vani can't hear you yet. Allow the microphone in your browser, or type below.",
    howToAllow: "How to allow",
    allowSteps: [
      "Tap the lock or settings icon next to the website address.",
      "Set Microphone to Allow.",
      "Reload this page, or type your question in the box below."
    ],
    nothingHeardText: "We didn't catch that. Try again, closer to the phone.",
    tryAgain: "Try again",
    noMatchText: "No scheme matched yet.",
    chipState: "State?",
    chipCategory: "Category?",
    serverErrorText: "Something went wrong on our side.",
    offlineText: "You're offline. Reconnect to ask Vani.",
    chooseLanguageTitle: "Choose a language",
    close: "Close",
    aboutTitle: "About Vani",
    howVaniWorks: "How Vani works",
    step1Title: "Listen",
    step1Body: "Speak or type in any of 12 Indian languages.",
    step2Title: "Check",
    step2Body: "Vani searches official scheme rules for your state and need.",
    step3Title: "Speak back",
    step3Body: "Get a plain answer, a voice reply, and steps to apply.",
    factsSchemes: "Schemes",
    factsLanguages: "Languages",
    factsSpeech: "Speech",
    speechReady: "Active",
    speechDevice: "Device voice",
    whyMatchedState: "Matches your state ({value})",
    whyMatchedCentral: "Available across India",
    whyMatchedCategory: "Matches category ({value})",
    whyMatchedGroup: "Matches {value}",
  },

  "hi-IN": {
    autoDetect: "स्वतः पहचानें", // needs native review
    autoDetectDesc: "किसी भी भाषा में बोलें", // needs native review
    langButtonLabel: "भाषा चुनें", // needs native review
    about: "जानकारी", // needs native review
    newChat: "नई बातचीत", // needs native review
    heroTitle: "सहज बोलें।\nअपने लिए सही योजनाएँ खोजें।", // needs native review
    heroSub: "अपनी भाषा में पूछें। वाणी सरकारी नियम जाँचकर बोलकर जवाब देती है।", // needs native review
    tapToSpeak: "बोलने के लिए दबाएँ", // needs native review
    startRecording: "रिकॉर्डिंग शुरू करें", // needs native review
    stopRecording: "रिकॉर्डिंग रोकें", // needs native review
    listeningLabel: "सुन रहे हैं… रोकने के लिए दबाएँ", // needs native review
    processingLabel: "समझ रहे हैं…", // needs native review
    inputPlaceholder: "या अपना सवाल लिखें", // needs native review
    sendQuestion: "सवाल भेजें", // needs native review
    enterToSend: "भेजने के लिए Enter दबाएँ", // needs native review
    trySample: "उदाहरण सुनें", // needs native review
    playSample: "उदाहरण चलाएँ", // needs native review
    footerNote: "योजना की जानकारी बदल सकती है। आवेदन से पहले अपने नजदीकी कार्यालय में पुष्टि करें।", // needs native review
    detectedTag: "पहचानी गई", // needs native review
    selectedTag: "चुनी गई", // needs native review
    editQuestion: "बदलें", // needs native review
    wrongLanguage: "गलत भाषा?", // needs native review
    offlineAnswerTag: "ऑफ़लाइन सारांश", // needs native review
    playAnswer: "जवाब सुनें", // needs native review
    pauseAnswer: "रोकें", // needs native review
    replayAnswer: "फिर से सुनें", // needs native review
    seekAudio: "ऑडियो प्रगति", // needs native review
    playbackSpeed: "बोलने की गति", // needs native review
    browserSpeech: "फ़ोन की आवाज़ से उत्तर", // needs native review
    schemesHeading: "आपके लिए योजनाएँ", // needs native review
    showMore: "{n} और दिखाएँ", // needs native review
    centralBadge: "केंद्र सरकार", // needs native review
    strongMatch: "उपयुक्त मिलान", // needs native review
    possibleMatch: "संभावित मिलान", // needs native review
    whyMatch: "क्यों", // needs native review
    docsTitle: "ज़रूरी दस्तावेज़", // needs native review
    showAllDocs: "{n} और दस्तावेज़ दिखाएँ", // needs native review
    hideExtraDocs: "कम दिखाएँ", // needs native review
    applyStepsTitle: "आवेदन कैसे करें", // needs native review
    applyOfficial: "आधिकारिक वेबसाइट पर आवेदन करें", // needs native review
    sourceLabel: "स्रोत", // needs native review
    helpfulPrompt: "क्या यह मददगार था?", // needs native review
    helpfulYes: "हाँ, मददगार था", // needs native review
    helpfulNo: "मददगार नहीं था", // needs native review
    helpfulThanks: "आपकी राय के लिए धन्यवाद।", // needs native review
    understoodAs: "हमने समझा", // needs native review
    understoodState: "राज्य", // needs native review
    understoodCategory: "श्रेणी", // needs native review
    understoodFocus: "विषय", // needs native review
    clearFilter: "{label} हटाएँ", // needs native review
    shareWhatsApp: "WhatsApp पर साझा करें", // needs native review
    printChecklist: "सूची प्रिंट करें", // needs native review
    micBlockedText: "वाणी आपको सुन नहीं पा रही है। ब्राउज़र में माइक्रोफ़ोन की अनुमति दें, या नीचे लिखें।", // needs native review
    howToAllow: "अनुमति कैसे दें", // needs native review
    allowSteps: [
      "वेबसाइट के पते के पास बने लॉक या सेटिंग चिह्न पर टैप करें।", // needs native review
      "माइक्रोफ़ोन को 'Allow' पर सेट करें।", // needs native review
      "पेज को रीलोड करें, या नीचे बॉक्स में अपना सवाल लिखें।" // needs native review
    ],
    nothingHeardText: "आवाज़ साफ़ नहीं आई। फ़ोन के थोड़ा पास आकर फिर से बोलें।", // needs native review
    tryAgain: "फिर से कोशिश करें", // needs native review
    noMatchText: "अभी कोई योजना नहीं मिली।", // needs native review
    chipState: "राज्य?", // needs native review
    chipCategory: "श्रेणी?", // needs native review
    serverErrorText: "हमारी तरफ़ से कुछ गड़बड़ हो गई।", // needs native review
    offlineText: "आप ऑफ़लाइन हैं। वाणी से पूछने के लिए इंटरनेट से जुड़ें।", // needs native review
    chooseLanguageTitle: "भाषा चुनें", // needs native review
    close: "बंद करें", // needs native review
    aboutTitle: "वाणी के बारे में", // needs native review
    howVaniWorks: "वाणी कैसे काम करती है", // needs native review
    step1Title: "सुनना", // needs native review
    step1Body: "12 भारतीय भाषाओं में से किसी में भी बोलें या लिखें।", // needs native review
    step2Title: "जाँचना", // needs native review
    step2Body: "वाणी आपके राज्य और ज़रूरत के हिसाब से सरकारी नियम खोजती है।", // needs native review
    step3Title: "बोलकर बताना", // needs native review
    step3Body: "सरल जवाब, आवाज़ में उत्तर और आवेदन के चरण पाएँ।", // needs native review
    factsSchemes: "योजनाएँ", // needs native review
    factsLanguages: "भाषाएँ", // needs native review
    factsSpeech: "आवाज़ सेवा", // needs native review
    speechReady: "सक्रिय", // needs native review
    speechDevice: "डिवाइस आवाज़", // needs native review
    whyMatchedState: "आपके राज्य से मेल ({value})", // needs native review
    whyMatchedCentral: "पूरे भारत में उपलब्ध", // needs native review
    whyMatchedCategory: "श्रेणी से मेल ({value})", // needs native review
    whyMatchedGroup: "{value} से मेल", // needs native review
  },

  "te-IN": {
    autoDetect: "స్వయంచాలకంగా గుర్తించు", // needs native review
    autoDetectDesc: "ఏ భాషలోనైనా మాట్లాడండి", // needs native review
    langButtonLabel: "భాషను ఎంచుకోండి", // needs native review
    about: "గురించి", // needs native review
    newChat: "కొత్త సంభాషణ", // needs native review
    heroTitle: "సహజంగా మాట్లాడండి.\nమీకు అర్హమైన పథకాలు తెలుసుకోండి.", // needs native review
    heroSub: "మీ స్వంత భాషలో అడగండి. వాణి ప్రభుత్వ నియమాలను చూసి మాటల్లో సమాధానం చెబుతుంది.", // needs native review
    tapToSpeak: "మాట్లాడటానికి నొక్కండి", // needs native review
    startRecording: "రికార్డింగ్ ప్రారంభించండి", // needs native review
    stopRecording: "రికార్డింగ్ ఆపండి", // needs native review
    listeningLabel: "వింటున్నాము… ఆపడానికి నొక్కండి", // needs native review
    processingLabel: "అర్థం చేసుకుంటున్నాము…", // needs native review
    inputPlaceholder: "లేదా మీ ప్రశ్నను టైప్ చేయండి", // needs native review
    sendQuestion: "ప్రశ్న పంపండి", // needs native review
    enterToSend: "పంపడానికి Enter నొక్కండి", // needs native review
    trySample: "ఒక ఉదాహరణ వినండి", // needs native review
    playSample: "ఉదాహరణ వినండి", // needs native review
    footerNote: "పథకం వివరాలు మారవచ్చు. దరఖాస్తు చేసే ముందు మీ స్థానిక కార్యాలయంలో నిర్ధారించుకోండి.", // needs native review
    detectedTag: "గుర్తించబడింది", // needs native review
    selectedTag: "ఎంచుకోబడింది", // needs native review
    editQuestion: "సవరించండి", // needs native review
    wrongLanguage: "తప్పు భాషా?", // needs native review
    offlineAnswerTag: "ఆఫ్‌లైన్ సారాంశం", // needs native review
    playAnswer: "సమాధానం వినండి", // needs native review
    pauseAnswer: "ఆపండి", // needs native review
    replayAnswer: "మళ్ళీ వినండి", // needs native review
    seekAudio: "ఆడియో సమయం", // needs native review
    playbackSpeed: "మాట్లాడే వేగం", // needs native review
    browserSpeech: "పరికర స్వరంతో సమాధానం", // needs native review
    schemesHeading: "మీ కోసం పథకాలు", // needs native review
    showMore: "మరో {n} చూపించు", // needs native review
    centralBadge: "కేంద్ర పథకం", // needs native review
    strongMatch: "సరైన సరిపోలిక", // needs native review
    possibleMatch: "సంభావ్య సరిపోలిక", // needs native review
    whyMatch: "ఎందుకు", // needs native review
    docsTitle: "అవసరమైన పత్రాలు", // needs native review
    showAllDocs: "మరో {n} పత్రాలు చూపించు", // needs native review
    hideExtraDocs: "తక్కువ చూపించు", // needs native review
    applyStepsTitle: "దరఖాస్తు విధానం", // needs native review
    applyOfficial: "అధికారిక వెబ్‌సైట్‌లో దరఖాస్తు చేయండి", // needs native review
    sourceLabel: "మూలం", // needs native review
    helpfulPrompt: "ఇది మీకు ఉపయోగపడిందా?", // needs native review
    helpfulYes: "అవును, ఉపయోగపడింది", // needs native review
    helpfulNo: "ఉపయోగపడలేదు", // needs native review
    helpfulThanks: "మీ అభిప్రాయానికి ధన్యవాదాలు.", // needs native review
    understoodAs: "ఇలా అర్థమైంది", // needs native review
    understoodState: "రాష్ట్రం", // needs native review
    understoodCategory: "వర్గం", // needs native review
    understoodFocus: "అంశం", // needs native review
    clearFilter: "{label} తీసివేయండి", // needs native review
    shareWhatsApp: "WhatsApp లో షేర్ చేయండి", // needs native review
    printChecklist: "జాబితా ప్రింట్ చేయండి", // needs native review
    micBlockedText: "వాణి మీ మాట వినలేకపోతోంది. బ్రౌజర్‌లో మైక్రోఫోన్ అనుమతి ఇవ్వండి, లేదా క్రింద టైప్ చేయండి.", // needs native review
    howToAllow: "అనుమతి ఎలా ఇవ్వాలి", // needs native review
    allowSteps: [
      "వెబ్‌సైట్ చిరునామా పక్కన ఉన్న లాక్ లేదా సెట్టింగ్స్ చిహ్నాన్ని నొక్కండి.", // needs native review
      "మైక్రోఫోన్‌ను 'Allow' కు మార్చండి.", // needs native review
      "పేజీని రీలోడ్ చేయండి, లేదా క్రింది బాక్స్‌లో మీ ప్రశ్నను టైప్ చేయండి." // needs native review
    ],
    nothingHeardText: "మాకు సరిగ్గా వినిపించలేదు. ఫోన్‌కు దగ్గరగా వచ్చి మళ్ళీ ప్రయత్నించండి.", // needs native review
    tryAgain: "మళ్ళీ ప్రయత్నించండి", // needs native review
    noMatchText: "ఇంకా ఏ పథకమూ సరిపోలలేదు.", // needs native review
    chipState: "రాష్ట్రం?", // needs native review
    chipCategory: "వర్గం?", // needs native review
    serverErrorText: "మా వైపు ఏదో లోపం జరిగింది.", // needs native review
    offlineText: "మీరు ఆఫ్‌లైన్‌లో ఉన్నారు. వాణిని అడగడానికి ఇంటర్నెట్‌ను కనెక్ట్ చేయండి.", // needs native review
    chooseLanguageTitle: "భాషను ఎంచుకోండి", // needs native review
    close: "మూసివేయండి", // needs native review
    aboutTitle: "వాణి గురించి", // needs native review
    howVaniWorks: "వాణి ఎలా పనిచేస్తుంది", // needs native review
    step1Title: "వినడం", // needs native review
    step1Body: "12 భారతీయ భాషలలో ఏదైనా భాషలో మాట్లాడండి లేదా టైప్ చేయండి.", // needs native review
    step2Title: "తనిఖీ చేయడం", // needs native review
    step2Body: "మీ రాష్ట్రం మరియు అవసరానికి తగిన ప్రభుత్వ నియమాలను వాణి వెతుకుతుంది.", // needs native review
    step3Title: "తిరిగి చెప్పడం", // needs native review
    step3Body: "సులభమైన సమాధానం, మాటల్లో వివరణ మరియు దరఖాస్తు దశలను పొందండి.", // needs native review
    factsSchemes: "పథకాలు", // needs native review
    factsLanguages: "భాషలు", // needs native review
    factsSpeech: "వాయిస్ సేవ", // needs native review
    speechReady: "సిద్ధంగా ఉంది", // needs native review
    speechDevice: "పరికర స్వరం", // needs native review
    whyMatchedState: "మీ రాష్ట్రంతో సరిపోలుతుంది ({value})", // needs native review
    whyMatchedCentral: "భారతదేశం అంతటా అందుబాటులో ఉంది", // needs native review
    whyMatchedCategory: "వర్గంతో సరిపోలుతుంది ({value})", // needs native review
    whyMatchedGroup: "{value} తో సరిపోలుతుంది", // needs native review
  },
};

export function t(key, lang = "en-IN", vars = {}) {
  const dict = STRINGS[lang] || STRINGS["en-IN"];
  let val = dict[key];
  if (val === undefined) {
    val = STRINGS["en-IN"][key];
  }
  if (typeof val !== "string") return val;
  return val.replace(/\{(\w+)\}/g, (_, name) => (vars[name] !== undefined ? String(vars[name]) : ""));
}

export function getLanguageInfo(code) {
  return LANGUAGES.find((l) => l.code === code) || null;
}
