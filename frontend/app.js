const notice = document.querySelector("#api-notice");
const currentYear = document.querySelector("#current-year");
const apiBaseUrl = (window.PORTFOLIO_API_BASE_URL || "").replace(/\/$/, "");
currentYear.textContent = new Date().getFullYear();

const text = (element, value) => {
  element.textContent = value ?? "";
};

const make = (tag, className, value) => {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (value !== undefined) element.textContent = value;
  return element;
};

async function getJson(path) {
  const response = await fetch(`${apiBaseUrl}${path}`, { headers: { Accept: "application/json" } });
  if (!response.ok) throw new Error(`Request failed (${response.status}): ${path}`);
  return response.json();
}

function renderProjects(projects) {
  const list = document.querySelector("#projects-list");
  list.replaceChildren();
  projects.forEach((project, index) => {
    const card = make("article", "project-card");
    card.append(make("span", "project-number", `PROJECT / ${String(index + 1).padStart(2, "0")}`));
    const title = make("h3", "", project.title);
    if (project.project_url) {
      const link = make("a", "project-link", "↗");
      link.href = project.project_url;
      link.target = "_blank";
      link.rel = "noopener noreferrer";
      link.setAttribute("aria-label", `Open ${project.title}`);
      card.append(link);
    }
    card.append(title, make("p", "", project.description));
    const tags = make("div", "project-tags");
    (project.technologies ?? []).forEach((technology) => tags.append(make("span", "", technology)));
    card.append(tags);
    list.append(card);
  });
}

function renderSkills(skills) {
  const groups = document.querySelector("#skills-list");
  groups.replaceChildren();
  const categorized = new Map();
  skills.forEach((skill) => {
    if (!categorized.has(skill.category)) categorized.set(skill.category, []);
    categorized.get(skill.category).push(skill.name);
  });
  categorized.forEach((names, category) => {
    const group = make("section", "skill-group");
    group.append(make("h3", "", category));
    const chips = make("div", "skill-chips");
    names.forEach((name) => chips.append(make("span", "", name)));
    group.append(chips);
    groups.append(group);
  });
}

function renderServices(services) {
  const list = document.querySelector("#services-list");
  list.replaceChildren();
  const symbols = { store: "↗", settings: "⚙", search: "⌕", edit: "✎", box: "◇", globe: "◎", chat: "☏", chart: "▥", spark: "✦", code: "</>" };
  services.forEach((service) => {
    const card = make("article", "service-card");
    card.append(make("span", "service-icon", symbols[service.icon] ?? "✦"));
    card.append(make("h3", "", service.title), make("p", "", service.description));
    list.append(card);
  });
}

function renderExperience(experience) {
  const list = document.querySelector("#experience-list");
  list.replaceChildren();
  experience.forEach((item) => {
    const row = make("article", "timeline-item");
    row.append(make("span", "timeline-marker"));
    const content = make("div");
    content.append(make("h3", "", item.title), make("p", "", item.summary));
    row.append(content);
    list.append(row);
  });
}

function renderSocialLinks(links) {
  const list = document.querySelector("#social-links");
  list.replaceChildren();
  const labels = { linkedin: "LinkedIn", facebook: "Facebook", whatsapp: "WhatsApp", email: "Email" };
  Object.entries(links ?? {}).forEach(([name, url]) => {
    if (!url) return;
    const link = make("a", "", labels[name] ?? name);
    link.href = name === "email" ? `mailto:${url}` : url;
    if (name !== "email") {
      link.target = "_blank";
      link.rel = "noopener noreferrer";
    }
    list.append(link);
  });
}

function renderProfilePhoto(profile) {
  const photo = document.querySelector("#profile-photo");
  const fallback = document.querySelector("#photo-fallback");
  photo.addEventListener("error", () => {
    console.error(`Could not load profile photo: ${profile.profile_image_url}`);
    photo.hidden = true;
    fallback.hidden = false;
  }, { once: true });

  if (profile.profile_image_url) {
    photo.src = profile.profile_image_url;
    photo.alt = `Portrait of ${profile.name}`;
    photo.hidden = false;
    fallback.hidden = true;
  }
}

async function loadPortfolio() {
  try {
    const [profile, projects, skills, services, experience] = await Promise.all([
      getJson("/api/profile"),
      getJson("/api/projects"),
      getJson("/api/skills"),
      getJson("/api/services"),
      getJson("/api/experience"),
    ]);
    document.title = `${profile.name} | Portfolio`;
    text(document.querySelector("#profile-intro"), profile.intro);
    text(document.querySelector("#profile-about"), profile.about);
    text(document.querySelector("#profile-location"), profile.location);
    text(document.querySelector("#about-location"), profile.location);
    text(document.querySelector("#career-goals"), profile.career_goals);
    renderProfilePhoto(profile);
    renderProjects(projects);
    renderSkills(skills);
    renderServices(services);
    renderExperience(experience);
    renderSocialLinks(profile.social_links);
  } catch (error) {
    notice.hidden = false;
    notice.textContent = "Portfolio details could not load. Please check that the portfolio server is running and try refreshing.";
    console.error("Could not load portfolio content.", error);
  }
}

const menuButton = document.querySelector(".menu-toggle");
const navigation = document.querySelector("#primary-nav");
menuButton.addEventListener("click", () => {
  const isOpen = menuButton.getAttribute("aria-expanded") === "true";
  menuButton.setAttribute("aria-expanded", String(!isOpen));
  navigation.classList.toggle("is-open", !isOpen);
});
navigation.addEventListener("click", (event) => {
  if (event.target.closest("a")) {
    menuButton.setAttribute("aria-expanded", "false");
    navigation.classList.remove("is-open");
  }
});

document.querySelector("#contact-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = form.querySelector("button[type='submit']");
  const message = document.querySelector("#form-message");
  button.disabled = true;
  message.textContent = "Sending your message...";
  try {
    const values = Object.fromEntries(new FormData(form).entries());
    const response = await fetch(`${apiBaseUrl}/api/contact`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(values),
    });
    const result = await response.json();
    if (!response.ok) {
      throw new Error(result.detail ?? `Message could not be sent (${response.status}).`);
    }
    message.textContent = result.notice;
    if (result.saved) form.reset();
  } catch (error) {
    message.textContent = error.message || "Your message could not be sent. Please try again.";
    console.error("Could not send contact message.", error);
  } finally {
    button.disabled = false;
  }
});

loadPortfolio();
