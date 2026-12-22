"use strict";

/* =========================================================
   Equation Blocks — community.js
   「みんなの問題」の保存先（Firestore）とログイン（Googleアカウント）をまとめたもの。
   ゲーム本体(index.html)とエディタ(editor.html)の両方から window.Community として使う。

   Firestoreのデータ:
     puzzles/{自動ID}        … 公開された問題。誰でも読める
       name, hint, authorName, authorUid, category("basic"|"advanced"),
       level（grid と walls のJSON文字列。Firestoreは2次元配列を保存できないため）, createdAt
     reports/{問題ID}_{uid}  … 通報。1人1問につき1件。読めるのは管理者だけ
     admins/{uid}            … この文書がある人は、どの問題でも削除できる。
                               Firebaseコンソールからだけ追加できる
   読み書きの制限は firestore.rules にある。項目や文字数を変える時は両方を直すこと。
   ========================================================= */

window.Community = (() => {
  const SDK = "https://www.gstatic.com/firebasejs/12.17.1";
  // index.html の firebaseConfig と同じ値
  const CONFIG = {
    apiKey: "AIzaSyAGiWasLCp7ap4jQJXQBZCYkvfVSdtw7DE",
    authDomain: "calculate-block-game.firebaseapp.com",
    projectId: "calculate-block-game",
    storageBucket: "calculate-block-game.firebasestorage.app",
    messagingSenderId: "765963627107",
    appId: "1:765963627107:web:cc710740123b97e3d82656",
    measurementId: "G-S726G56E8Q",
  };

  const LIMITS = { name: 40, hint: 200, authorName: 20, level: 30000, width: 40, height: 30 };
  const PAGE_SIZE = 20;
  const MINE_LIMIT = 100;

  // 一度だけ実行し、失敗した時は次の呼び出しでやり直す
  function once(fn) {
    let promise = null;
    return () => {
      if (!promise) promise = fn().catch((e) => { promise = null; throw e; });
      return promise;
    };
  }

  const loadApp = once(async () => {
    const m = await import(`${SDK}/firebase-app.js`);
    return m.getApps().length ? m.getApp() : m.initializeApp(CONFIG);
  });

  const loadStore = once(async () => {
    const [app, m] = await Promise.all([loadApp(), import(`${SDK}/firebase-firestore-lite.js`)]);
    return { m, db: m.getFirestore(app) };
  });

  const loadAuth = once(async () => {
    const [app, m] = await Promise.all([loadApp(), import(`${SDK}/firebase-auth.js`)]);
    const auth = m.getAuth(app);
    await auth.authStateReady();
    return { m, auth };
  });

  /* ---- ログイン ---- */

  async function currentUser() {
    return (await loadAuth()).auth.currentUser;
  }

  // ポップアップはボタンを押した直後でないとブラウザに止められるので、
  // 呼び出す側は、先に currentUser() で読み込みを済ませてからボタンを押せるようにすること。
  async function signIn() {
    const { m, auth } = await loadAuth();
    return (await m.signInWithPopup(auth, new m.GoogleAuthProvider())).user;
  }

  async function signOut() {
    const { m, auth } = await loadAuth();
    await m.signOut(auth);
  }

  async function isAdmin() {
    const user = await currentUser();
    if (!user) return false;
    const { m, db } = await loadStore();
    return (await m.getDoc(m.doc(db, "admins", user.uid))).exists();
  }

  /* ---- 問題 ---- */

  // 公開された問題は誰でも作れるデータなので、盤面として読める形かどうかを確かめてから使う
  function parseLevel(text) {
    const data = JSON.parse(text);
    const isRows = (rows, maxRows, maxCols) =>
      Array.isArray(rows) && rows.length <= maxRows &&
      rows.every((r) => Array.isArray(r) && r.length <= maxCols && r.every((t) => typeof t === "string"));
    const walls = data && data.walls;
    if (
      !data || !isRows(data.grid, LIMITS.height, LIMITS.width) ||
      !data.grid.length || !data.grid[0].length ||
      !walls || !isRows(walls.v, LIMITS.height, LIMITS.width) || !isRows(walls.h, LIMITS.height, LIMITS.width)
    ) {
      throw new Error("invalid level data");
    }
    return { grid: data.grid, walls: { v: walls.v, h: walls.h } };
  }

  const cache = new Map(); // id -> puzzle（「最初から」などで読み直さないため）

  function fromDoc(d) {
    const v = d.data();
    const puzzle = {
      id: d.id,
      name: v.name,
      hint: v.hint,
      authorName: v.authorName,
      authorUid: v.authorUid,
      category: v.category,
      level: v.level,
      createdAt: v.createdAt.toDate(),
    };
    cache.set(d.id, puzzle);
    return puzzle;
  }

  // 新しい順に1ページ分。続きは、返ってきた cursor を渡して読む（続きが無ければ null）
  async function listPuzzles(cursor) {
    const { m, db } = await loadStore();
    const parts = [m.orderBy("createdAt", "desc")];
    if (cursor) parts.push(m.startAfter(cursor));
    const { docs } = await m.getDocs(m.query(m.collection(db, "puzzles"), ...parts, m.limit(PAGE_SIZE)));
    return { puzzles: docs.map(fromDoc), cursor: docs.length === PAGE_SIZE ? docs[docs.length - 1] : null };
  }

  async function listMyPuzzles() {
    const user = await currentUser();
    if (!user) return [];
    const { m, db } = await loadStore();
    const q = m.query(m.collection(db, "puzzles"), m.where("authorUid", "==", user.uid), m.limit(MINE_LIMIT));
    return (await m.getDocs(q)).docs.map(fromDoc).sort((a, b) => b.createdAt - a.createdAt);
  }

  // 見つからない時は null
  async function getPuzzle(id) {
    if (cache.has(id)) return cache.get(id);
    const { m, db } = await loadStore();
    const d = await m.getDoc(m.doc(db, "puzzles", id));
    return d.exists() ? fromDoc(d) : null;
  }

  // 公開して、新しい問題のIDを返す
  async function publish({ name, hint, authorName, grid, walls }) {
    const user = await currentUser();
    if (!user) throw new Error("not signed in");
    const { m, db } = await loadStore();
    const usesLetters = grid.flat().some((t) => /^([a-z]|:=)!?$/.test(t));
    const ref = await m.addDoc(m.collection(db, "puzzles"), {
      name,
      hint,
      authorName,
      authorUid: user.uid,
      category: usesLetters ? "advanced" : "basic",
      level: JSON.stringify({ grid, walls }),
      createdAt: m.serverTimestamp(),
    });
    return ref.id;
  }

  async function removePuzzle(id) {
    const { m, db } = await loadStore();
    await m.deleteDoc(m.doc(db, "puzzles", id));
    cache.delete(id);
  }

  async function report(id, reason) {
    const user = await currentUser();
    if (!user) throw new Error("not signed in");
    const { m, db } = await loadStore();
    await m.setDoc(m.doc(db, "reports", `${id}_${user.uid}`), {
      puzzleId: id,
      reporterUid: user.uid,
      reason,
      createdAt: m.serverTimestamp(),
    });
  }

  // 画面に出すエラー文。何も出さなくてよい時（本人がログインをやめた時）は空文字
  function errorText(e) {
    const code = (e && e.code) || "";
    if (code === "auth/popup-closed-by-user" || code === "auth/cancelled-popup-request") return "";
    if (code === "auth/popup-blocked") return "ログイン画面がブラウザに止められました。ポップアップを許可して、もう一度押してください。";
    if (code === "auth/unauthorized-domain") return "このページからはログインできません。ゲームのサイトの「問題を作る」から開いてください。";
    if (code === "permission-denied") return "受け付けられませんでした。ログインし直して、もう一度お試しください。";
    return "通信に失敗しました。少し待ってから、もう一度お試しください。";
  }

  return {
    LIMITS, currentUser, signIn, signOut, isAdmin,
    parseLevel, listPuzzles, listMyPuzzles, getPuzzle, publish, removePuzzle, report, errorText,
  };
})();
