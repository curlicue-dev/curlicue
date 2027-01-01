// How much this page says: 1 for people who never used an AI, 2 for those who set up the computers of the family, 3 for those who run models at home.
// It runs before anything is drawn, so that the page does not jump. What was chosen stays in this browser, and a link can ask for one: /?detail=simple, techy or full
{
  const NAMES = ["simple", "techy", "full"], root = document.documentElement;
  let level = NAMES.indexOf(new URLSearchParams(location.search).get("detail")) + 1;
  if (!level) try { level = Number(localStorage.getItem("detail")); } catch { /* then the simple one */ }
  root.dataset.level = root.dataset.to = [1, 2, 3].includes(level) ? level : 1; root.classList.add("live");
}
