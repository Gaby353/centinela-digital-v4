const copy = {
  es: {
    title: "Violentómetro",
    intro: "Reconoce señales de violencia en una relación o en tu entorno.",
    prompt: "¿Qué conducta quieres identificar?",
    guidance: "Una sola conducta puede ser motivo para buscar apoyo. El indicador muestra el nivel de alerta de cada señal.",
    help: "Encontrar apoyo",
    signals: [
      ["Burlas y humillaciones", "Te ridiculiza, te insulta o te hace sentir menos.", "Señal de alerta"],
      ["Control y aislamiento", "Revisa tu teléfono, te aleja de tus amistades o controla tu dinero.", "Señal de alerta"],
      ["Presión y acoso", "Insiste después de que dices que no, te sigue o te vigila.", "Busca apoyo"],
      ["Amenazas e intimidación", "Te amenaza o daña tus pertenencias para asustarte.", "Busca apoyo"],
      ["Agresión física o sexual", "Te golpea, te impide salir o realiza actos sexuales sin tu consentimiento.", "Peligro inmediato si está ocurriendo"],
    ],
  },
  en: {
    title: "Violence meter",
    intro: "Recognize warning signs of abuse in a relationship or in your surroundings.",
    prompt: "Which behavior do you want to identify?",
    guidance: "Any one of these behaviors can be a reason to seek help. The meter shows the alert level for each sign.",
    help: "Find support (in Spanish)",
    signals: [
      ["Mockery and humiliation", "They ridicule you, insult you, or put you down.", "Warning sign"],
      ["Control and isolation", "They check your phone, isolate you from friends, or control your money.", "Warning sign"],
      ["Pressure and harassment", "They keep pushing after you say no, follow you, or monitor you.", "Seek support"],
      ["Threats and intimidation", "They threaten you or damage your belongings to frighten you.", "Seek support"],
      ["Physical or sexual assault", "They hit you, stop you from leaving, or engage in sexual acts without your consent.", "Immediate danger if happening now"],
    ],
  },
};

export function violenceMeter(language) {
  const text = copy[language];
  return `<section class="container violence-meter" lang="${language}">
    <div class="violence-meter-panel">
      <nav class="violence-meter-languages" aria-label="${language === "en" ? "Display language" : "Idioma de la sección"}">
        <a href="#violentometro" lang="es"${language === "es" ? ' aria-current="page"' : ""}>Español</a>
        <a href="#violentometro/en" lang="en"${language === "en" ? ' aria-current="page"' : ""}>English</a>
      </nav>
      <h1>${text.title}</h1>
      <p>${text.intro}</p>
      <fieldset class="violence-meter-options" aria-describedby="violence-meter-guidance">
        <legend>${text.prompt}</legend>
        <div class="violence-meter-scale" aria-hidden="true"><span></span></div>
        <div class="violence-meter-signals">
          ${text.signals.map(([name, description, alert], index) => `
            <label class="violence-meter-signal">
              <input type="radio" name="violence-signal" value="${index}" />
              <span><strong>${name}</strong><span>${description}</span><small>${alert}</small></span>
            </label>`).join("")}
        </div>
      </fieldset>
      <p id="violence-meter-guidance">${text.guidance}</p>
      <a class="btn secondary" href="#directorio">${text.help}</a>
    </div>
  </section>`;
}
