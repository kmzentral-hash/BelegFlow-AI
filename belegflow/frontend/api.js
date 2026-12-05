import { clearFocus } from "./flow_context.js";
let sessionToken = null;



export function setSession(token) {
    markClientActivity();

    sessionToken = token;

}



export function clearSession() {

    sessionToken = null;
    pendingAnalytics.clear();
    clearFocus();
    window.dispatchEvent(new Event("workspace-cleared"));

}



export function hasSession() {

    return Boolean(sessionToken);

}



export async function api(path, options = {}) {

    if (!sessionToken) {

        throw new Error("Keine aktive Sitzung");

    }



    if (!path.startsWith("/api/")) {

        throw new Error("Invalid API path");

    }



    const headers = new Headers(options.headers || {});



    headers.set("X-BelegFlow-Browser", "1");



    if (options.body && !headers.has("Content-Type")) {

        headers.set(

            "Content-Type",

            "application/json"

        );

    }



    const response = await fetch(path, {

        ...options,

        headers,

        cache: "no-store",

        credentials: "same-origin",

        redirect: "error"

    });



    if (response.status === 401) {

        clearSession();



        window.dispatchEvent(

            new Event("session-expired")

        );



        throw new Error("Sitzung abgelaufen");

    }



    if (response.status === 409) {
        const error = new Error(
            "Eine andere Verarbeitung ist aktiv"
        );
        error.status = 409;
        throw error;
    }



    
    if (!response.ok) {
        let detail = "";

        try {
            const payload = await response.json();

            if (typeof payload.detail === "string") {
                detail = payload.detail;
            } else if (Array.isArray(payload.detail)) {
                detail = payload.detail.map(item => {
                    const location = Array.isArray(item.loc)
                        ? item.loc.join(".")
                        : "";

                    return `${location}: ${item.msg || "Invalid value"}`;
                }).join("; ");
            }
        } catch {
            detail = "";
        }

        detail = detail.slice(0, 1000);

        const error = new Error(
            `Backend-Fehler (${response.status})`
            + (detail ? `: ${detail}` : "")
        );

        error.status = response.status;

        throw error;
    }




    
    if (options.responseType === "blob") {
        return response.blob();
    }

    return response.json();
    

}



const pendingAnalytics = new Map();

async function loadAnalytics(year) {
    const params = new URLSearchParams({
        date_from: `${year}-01-01`,
        date_to: `${year}-12-31`
    });

    const path = `/api/v2/finance/analytics?${params}`;
    const delays = [400, 800, 1600];

    for (let attempt = 0; ; attempt++) {
        if (!hasSession()) {
            throw new Error("Keine aktive Sitzung");
        }

        try {
            return await api(path);
        } catch (error) {
            if (
                error.status !== 409 ||
                attempt >= delays.length
            ) {
                throw error;
            }

            await new Promise(resolve =>
                setTimeout(resolve, delays[attempt])
            );
        }
    }
}

export function analytics(year) {
    if (pendingAnalytics.has(year)) {
        return pendingAnalytics.get(year);
    }

    const request = loadAnalytics(year).finally(() => {
        if (pendingAnalytics.get(year) === request) {
            pendingAnalytics.delete(year);
        }
    });

    pendingAnalytics.set(year, request);

    return request;
}



// NATIVE_LOGIN_V1



export async function login(password) {
    return workspaceLogin(password);
}

export async function logout() {

    try {

        if (hasSession()) {

            await api("/api/lock", {

                method: "POST"

            });

        }

    } finally {

        clearSession();

    }

}





// FIRST_RUN_SETUP_V2



export async function workspaceStatus() {

    const response = await fetch("/api/setup/status", {

        headers: {"X-BelegFlow-Browser": "1"},
        cache: "no-store",

        redirect: "error",

        credentials: "same-origin"

    });



    if (!response.ok) {

        throw new Error("Workspace-Status nicht verfügbar.");

    }



    return response.json();

}



export async function workspaceLogin(password, confirmation = null) {

    const setup = confirmation !== null;



    const payload = setup

        ? {

            password,

            password_confirm: confirmation

        }

        : { password };



    const response = await fetch(

        setup ? "/api/setup/create" : "/api/unlock",

        {

            method: "POST",

            headers: {

                "Content-Type": "application/json",
                "X-BelegFlow-Browser": "1"

            },

            body: JSON.stringify(payload),

            credentials: "same-origin",

            cache: "no-store",

            redirect: "error"

        }

    );



    if (response.status === 401) {

        throw new Error("Passwort konnte nicht bestätigt werden.");

    }



    if (response.status === 409) {

        throw new Error(

            "Workspace-Status hat sich geändert. "

            + "Bitte Anmeldung erneut öffnen."

        );

    }



    if (response.status === 429) {

        throw new Error("Bitte versuche es später erneut.");

    }



    if (!response.ok) {

        throw new Error(

            `Anmeldung fehlgeschlagen (${response.status})`

        );

    }



    const result = await response.json();



    if (result.authenticated !== true) {
        throw new Error("Session not confirmed");
    }

    setSession(true);
    return {expiresIn: result.expires_in};

}



export async function workspaceLogout() {

    try {

        if (hasSession()) {

            await api("/api/lock", {

                method: "POST"

            });

        }

    } finally {

        clearSession();

    }

}


// DOCUMENT_CONNECTION_V1
const documentRoutes = {"list": "/api/documents", "upload": "/api/documents", "download": "/api/documents/{document_id}"};


export async function listDocuments() {
    const response = await api(documentRoutes.list);

    const records = Array.isArray(response)
        ? response
        : response.documents;

    if (!Array.isArray(records)) {
        throw new Error(
            "Unerwartetes Dokumentenlistenformat."
        );
    }

    return records;
}

export async function uploadDocument(file) {
    if (!(file instanceof File)) {
        throw new Error("Invalid file");
    }

    if (
        file.size === 0 ||
        file.size > 25 * 1024 * 1024
    ) {
        throw new Error("Invalid file size");
    }

    // The existing backend uses a binary request body.
    // Header filenames must be representable as HTTP values.

    if (!/^[\x20-\x7E]+$/.test(file.name)) {
        throw new Error(
            "Bitte fuer den Import einen ASCII-Dateinamen verwenden."
        );
    }

    return api(documentRoutes.upload, {
        method: "POST",
        headers: {
            "Content-Type": "application/octet-stream",
            "X-Filename": file.name
        },
        body: file
    });
}

export async function downloadDocument(id, filename) {
    if (!/^[0-9a-f-]{36}$/i.test(id)) {
        throw new Error("Invalid document ID");
    }

    const path = documentRoutes.download.replace(
        "{document_id}",
        encodeURIComponent(id)
    );

    const blob = await api(path, {
        responseType: "blob"
    });

    if (!hasSession()) {
        throw new Error("Sitzung abgelaufen");
    }

    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");

    link.href = url;

    link.download = String(
        filename || "document"
    ).replace(/[\/\\\x00-\x1f]/g, "_");

    document.body.append(link);

    try {
        link.click();
    } finally {
        link.remove();

        setTimeout(() => {
            URL.revokeObjectURL(url);
        }, 1000);
    }
}


// M6.9A CLIENT IDLE LOCK

const CLIENT_IDLE_LIMIT = 15 * 60 * 1000;

let clientLastActivity = Date.now();

let clientLockPending = false;

function markClientActivity() {
    clientLastActivity = Date.now();
}

async function checkClientIdle() {
    if (
        !hasSession() ||
        clientLockPending ||
        Date.now() - clientLastActivity < CLIENT_IDLE_LIMIT
    ) {
        return;
    }

    clientLockPending = true;

    try {
        await workspaceLogout();
    } catch {
        clearSession();
    } finally {
        clientLockPending = false;

        window.dispatchEvent(
            new Event("session-expired")
        );
    }
}

for (const name of [
    "pointerdown",
    "keydown",
    "touchstart"
]) {
    window.addEventListener(
        name,
        markClientActivity,
        { passive: true }
    );
}

window.setInterval(checkClientIdle, 1000);

document.addEventListener(
    "visibilitychange",
    () => {
        if (!document.hidden) {
            void checkClientIdle();
        }
    }
);


// M6.9D RESTORE BROWSER SESSION

export async function restoreSession() {
    clearSession();

    const response = await fetch(
        "/api/v2/session/status",
        {
            headers: {
                "X-BelegFlow-Browser": "1"
            },
            credentials: "same-origin",
            cache: "no-store",
            redirect: "error"
        }
    );

    if (response.status === 401) {
        return false;
    }

    if (!response.ok) {
        throw new Error(
            `Session validation failed (${response.status})`
        );
    }

    const result = await response.json();

    if (result.authenticated === true) {
        setSession(true);
        return true;
    }

    return false;
}
