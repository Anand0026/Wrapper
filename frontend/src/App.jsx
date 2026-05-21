import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

const API_URL = `http://${window.location.hostname}:8000`;

function App() {
  const [email, setEmail] = useState("gladwin@hanomi.ai");
  const [password, setPassword] = useState("362002@Gwin");
  const [extensions, setExtensions] = useState(".par, .prt");
  const [isRunning, setIsRunning] = useState(false);
  const [fileCount, setFileCount] = useState(0);
  const [currentModel, setCurrentModel] = useState("None");
  const [logs, setLogs] = useState(["[System] Ready to start."]);
  const [fileCounts, setFileCounts] = useState({
    ".par": 0, ".psm": 0, ".asm": 0, ".prt": 0, ".sldprt": 0,
    ".sldasm": 0, ".ipt": 0, ".iam": 0, ".dwg": 0, ".catpart": 0,
    ".catproduct": 0, ".step": 0, ".stp": 0, ".iges": 0, ".igs": 0,
    ".stl": 0, ".x_t": 0, ".x_b": 0, ".sat": 0, ".3dm": 0
  });

  // Count file extensions from logs
  function countFilesFromLogs(logLines) {
    const counts = {".par": 0, ".prt": 0, ".ipt": 0};
    logLines.forEach(log => {
      // Look for patterns like "Downloaded 18 file(s)" and extract extension counts like ".par: 20"
      const parMatch = log.match(/\.par:\s*(\d+)/);
      const prtMatch = log.match(/\.prt:\s*(\d+)/);
      const iptMatch = log.match(/\.ipt:\s*(\d+)/);
      if (parMatch) counts[".par"] = parseInt(parMatch[1]);
      if (prtMatch) counts[".prt"] = parseInt(prtMatch[1]);
      if (iptMatch) counts[".ipt"] = parseInt(iptMatch[1]);
    });
    return counts;
  }

  useEffect(() => {
    const interval = setInterval(updateStatus, 2000);
    return () => clearInterval(interval);
  }, []);

  async function updateStatus() {
    try {
      const res = await fetch(`${API_URL}/status`);
      if (!res.ok) throw new Error(`Status: ${res.status}`);
      const data = await res.json();
      setFileCount(data.files_downloaded || 0);
      setCurrentModel(data.current_model || "None");
      setIsRunning(data.is_running || false);

      // Use file_counts from status if available
      if (data.file_counts) {
        setFileCounts(data.file_counts);
      }

      // Fetch logs
      const logRes = await fetch(`${API_URL}/logs`);
      if (logRes.ok) {
        const logData = await logRes.json();
        setLogs(logData.logs || []);
      }
    } catch (err) {
      console.error("Status update failed:", err);
    }
  }

  async function startScraper() {
    const config = {
      email: email,
      password: password,
      extensions: extensions.split(',').map(e => e.trim()),
      headless: true
    };
    try {
      const res = await fetch(`${API_URL}/start`, {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(config)
      });
      if (!res.ok) throw new Error(`Start failed: ${res.status}`);
      addLog("[User] Scraper started");
      setIsRunning(true);
    } catch (err) {
      addLog(`[Error] ${err.message}`);
    }
  }

  async function stopScraper() {
    try {
      const res = await fetch(`${API_URL}/stop`, {method: 'POST'});
      if (!res.ok) throw new Error(`Stop failed: ${res.status}`);
      addLog("[User] Scraper stopped");
      setIsRunning(false);
    } catch (err) {
      addLog(`[Error] ${err.message}`);
    }
  }

  function addLog(message) {
    setLogs(prev => [...prev, message].slice(-50));
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-blue-900 to-slate-900 text-white font-sans relative overflow-hidden">
      {/* Tech background pattern */}
      <div className="absolute inset-0 opacity-10">
        <svg width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse">
              <path d="M 40 0 L 0 0 0 40" fill="none" stroke="currentColor" strokeWidth="0.5"/>
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill="url(#grid)" />
        </svg>
      </div>

      <div className="relative z-10">
        {/* Hero Section */}
        <div className="min-h-96 flex items-center justify-between px-8 py-12 max-w-7xl mx-auto">
          <div className="flex-1">
            <h1 className="text-6xl font-bold mb-4">
              <span className="text-transparent bg-clip-text bg-gradient-to-r from-orange-400 to-orange-600">
                Hanomi
              </span>
              <br />
              <span className="text-orange-500 text-5xl">CAD-Scraper Dashboard</span>
            </h1>
            <p className="text-gray-300 text-lg mt-6 max-w-lg">
              Automate your CAD library downloads with intelligent scraping
            </p>
          </div>

          <div className="flex-1 text-center">
            <div className="inline-block text-6xl animate-bounce">🤖</div>
          </div>
        </div>

        {/* Main Content */}
        <div className="px-8 py-8 max-w-7xl mx-auto">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
            {/* Configuration Card */}
            <div className="lg:col-span-1">
              <div className="bg-gradient-to-br from-slate-800 to-slate-900 p-8 rounded-2xl shadow-2xl border border-cyan-500/20 backdrop-blur-sm">
                <h2 className="text-2xl font-bold mb-6 text-cyan-400">Configuration</h2>
                <div className="space-y-4">
                  <div>
                    <label className="block text-sm text-gray-300 mb-2 font-semibold">Email</label>
                    <input
                      type="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full bg-slate-700/50 border border-cyan-500/30 rounded-lg p-3 mt-1 focus:ring-2 focus:ring-cyan-400 focus:border-transparent text-white placeholder-gray-500 transition"
                      placeholder="your@email.com"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-gray-300 mb-2 font-semibold">Password</label>
                    <input
                      type="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      className="w-full bg-slate-700/50 border border-cyan-500/30 rounded-lg p-3 mt-1 focus:ring-2 focus:ring-cyan-400 focus:border-transparent text-white placeholder-gray-500 transition"
                      placeholder="••••••••"
                    />
                  </div>
                  <div>
                    <label className="block text-sm text-gray-300 mb-2 font-semibold">Extensions</label>
                    <input
                      type="text"
                      value={extensions}
                      onChange={(e) => setExtensions(e.target.value)}
                      className="w-full bg-slate-700/50 border border-cyan-500/30 rounded-lg p-3 mt-1 focus:ring-2 focus:ring-cyan-400 focus:border-transparent text-white placeholder-gray-500 transition"
                      placeholder=".par, .prt"
                    />
                  </div>
                  <button
                    onClick={startScraper}
                    disabled={isRunning}
                    className="w-full bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 disabled:from-gray-600 disabled:to-gray-700 text-white font-bold py-3 rounded-lg transition transform hover:scale-105 disabled:hover:scale-100 mt-6"
                  >
                    {isRunning ? "Scraping..." : "Start Scraping"}
                  </button>
                  {isRunning && (
                    <button
                      onClick={stopScraper}
                      className="w-full bg-gradient-to-r from-red-600 to-red-700 hover:from-red-500 hover:to-red-600 text-white font-bold py-3 rounded-lg transition transform hover:scale-105"
                    >
                      Stop Scraper
                    </button>
                  )}
                </div>
              </div>
            </div>

            {/* Status & Logs */}
            <div className="lg:col-span-2 space-y-8">
              {/* Live Status Card */}
              <div className="bg-gradient-to-br from-slate-800 to-slate-900 p-8 rounded-2xl shadow-2xl border border-cyan-500/20 backdrop-blur-sm">
                <h2 className="text-2xl font-bold mb-6 text-cyan-400">Live Status</h2>
                <div className="grid grid-cols-3 gap-6">
                  <div className="bg-slate-700/50 p-6 rounded-xl border border-cyan-500/20">
                    <p className="text-gray-400 text-sm mb-2">System Status</p>
                    <span className={`inline-block px-4 py-2 rounded-full text-sm font-bold ${isRunning ? 'bg-green-900/50 text-green-300 animate-pulse border border-green-500/50' : 'bg-gray-700/50 text-gray-300 border border-gray-600/50'}`}>
                      {isRunning ? "🟢 RUNNING" : "⚪ IDLE"}
                    </span>
                  </div>
                  <div className="bg-slate-700/50 p-6 rounded-xl border border-cyan-500/20">
                    <p className="text-gray-400 text-sm mb-2">Files Downloaded</p>
                    <p className="text-4xl font-bold text-cyan-400">{fileCount}</p>
                  </div>
                  <div className="bg-slate-700/50 p-6 rounded-xl border border-cyan-500/20">
                    <p className="text-gray-400 text-sm mb-2">Current Model</p>
                    <p className="text-sm font-semibold text-blue-300 truncate">{currentModel}</p>
                  </div>
                </div>

                {/* File Type Breakdown */}
                <div className="mt-6 bg-black/30 p-6 rounded-xl border border-cyan-500/20">
                  <p className="text-gray-400 text-sm mb-4 font-semibold">📦 File Type Breakdown (All 20 Formats)</p>
                  <div className="grid grid-cols-5 gap-2">
                    {Object.entries(fileCounts).map(([ext, count]) => (
                      <div key={ext} className="flex items-center justify-between p-2 bg-slate-700/30 rounded-lg hover:bg-slate-700/50 transition">
                        <span className="text-gray-300 text-sm font-medium">{ext}</span>
                        <span className={`text-sm font-bold ${count > 0 ? "text-green-400" : "text-gray-500"}`}>{count}</span>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Logs Card */}
              <div className="bg-gradient-to-br from-slate-900 to-black p-6 rounded-2xl shadow-2xl border border-cyan-500/20 backdrop-blur-sm font-mono text-xs">
                <div className="text-cyan-400 mb-3 font-bold">{`>>> SCRAPER LOG OUTPUT:`}</div>
                <div className="h-48 overflow-y-auto space-y-1 bg-black/30 p-4 rounded-lg">
                  {logs.map((log, i) => (
                    <div key={i} className={log.includes("[Error]") ? "text-red-400" : log.includes("[User]") ? "text-cyan-400" : "text-green-400"}>
                      {log}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
