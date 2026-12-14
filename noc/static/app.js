function startAutoRefresh(url, targetId) {
    async function refresh() {
      try {
        const response = await fetch(url);
        if (response.status === 401) {
          window.location.href = "/login";
          return;
        }
        if (response.ok) {
          document.getElementById(targetId).innerHTML = await response.text();
          document.getElementById("updated").textContent = new Date().toLocaleTimeString();
        }
      } catch (error) {
        document.getElementById("updated").textContent = "NOC unreachable, retrying...";
      }
    }
  
    setInterval(refresh, 30000);
  }