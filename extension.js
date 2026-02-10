const vscode = require('vscode');
const { execFile, exec } = require('child_process');
const path = require('path');
const fs = require('fs');

function getPythonCommand() {
    return process.platform === 'win32' ? 'py' : 'python3';
}

function getVenvPython(filePath) {
    const workspaceFolder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(filePath));
    if (!workspaceFolder) {
        return null;
    }
    const venvPath = process.platform === 'win32'
        ? path.join(workspaceFolder.uri.fsPath, '.venv', 'Scripts', 'python.exe')
        : path.join(workspaceFolder.uri.fsPath, '.venv', 'bin', 'python');
    return fs.existsSync(venvPath) ? venvPath : null;
}

/**
 * Run a shell command and return stdout/stderr as a promise.
 */
function run(cmd, args = []) {
    return new Promise((resolve, reject) => {
        execFile(cmd, args, { timeout: 15000 }, (error, stdout, stderr) => {
            if (error) {
                reject({ error, stdout, stderr });
            } else {
                resolve({ stdout, stderr });
            }
        });
    });
}

/**
 * Check if Python is available.
 * Returns the working python command or null.
 */
async function findPython() {
    const candidates = process.platform === 'win32'
        ? ['py', 'python', 'python3']
        : ['python3', 'python'];
    for (const cmd of candidates) {
        try {
            await run(cmd, ['--version']);
            return cmd;
        } catch {
            // try next
        }
    }
    return null;
}

/**
 * Check if fpdf2 is installed for the given python command.
 */
async function checkFpdf2(pythonCmd) {
    try {
        await run(pythonCmd, ['-c', 'import fpdf; print(fpdf.__version__)']);
        return true;
    } catch {
        return false;
    }
}

/**
 * Try to install fpdf2 via pip.
 */
async function installFpdf2(pythonCmd) {
    try {
        await run(pythonCmd, ['-m', 'pip', 'install', 'fpdf2']);
        return true;
    } catch {
        return false;
    }
}

function activate(context) {
    const disposable = vscode.commands.registerCommand('md-to-pdf.convert', async (uri) => {
        // Get file path from context menu URI or active editor
        let filePath;
        if (uri && uri.fsPath) {
            filePath = uri.fsPath;
        } else if (vscode.window.activeTextEditor) {
            filePath = vscode.window.activeTextEditor.document.uri.fsPath;
        } else {
            vscode.window.showErrorMessage('No Markdown file open!');
            return;
        }

        if (!filePath.endsWith('.md')) {
            vscode.window.showErrorMessage('Not a Markdown file (.md)!');
            return;
        }

        // --- Dependency checks ---
        const venvPython = getVenvPython(filePath);
        const pythonCmd = venvPython || await findPython();
        if (!pythonCmd) {
            const install = await vscode.window.showErrorMessage(
                'Python not found! Install Python 3 to use MD to PDF.',
                'Download Python',
                'Help'
            );
            if (install === 'Download Python') {
                vscode.env.openExternal(vscode.Uri.parse('https://www.python.org/downloads/'));
            } else if (install === 'Help') {
                vscode.env.openExternal(vscode.Uri.parse(
                    process.platform === 'win32'
                        ? 'https://www.python.org/downloads/windows/'
                        : process.platform === 'darwin'
                            ? 'https://www.python.org/downloads/macos/'
                            : 'https://wiki.python.org/moin/BeginnersGuide/Download'
                ));
            }
            return;
        }

        const hasFpdf2 = await checkFpdf2(pythonCmd);
        if (!hasFpdf2) {
            const action = await vscode.window.showWarningMessage(
                'Python package "fpdf2" is not installed. It is required for MD to PDF conversion.',
                'Install fpdf2 now',
                'Show install command'
            );
            if (action === 'Install fpdf2 now') {
                const ok = await vscode.window.withProgress({
                    location: vscode.ProgressLocation.Notification,
                    title: 'Installing fpdf2...',
                    cancellable: false
                }, () => installFpdf2(pythonCmd));

                if (ok) {
                    vscode.window.showInformationMessage('fpdf2 installed successfully! Converting...');
                } else {
                    vscode.window.showErrorMessage(
                        `Could not install fpdf2 automatically. Run manually:\n${pythonCmd} -m pip install fpdf2`
                    );
                    return;
                }
            } else if (action === 'Show install command') {
                const terminal = vscode.window.createTerminal('MD to PDF');
                terminal.show();
                terminal.sendText(`${pythonCmd} -m pip install fpdf2`);
                return;
            } else {
                return;
            }
        }

        // --- Convert ---
        const workspaceFolder = vscode.workspace.getWorkspaceFolder(vscode.Uri.file(filePath));
        const workspaceScript = workspaceFolder
            ? path.join(workspaceFolder.uri.fsPath, 'md_to_pdf.py')
            : null;
        const scriptPath = workspaceScript && fs.existsSync(workspaceScript)
            ? workspaceScript
            : path.join(context.extensionPath, 'md_to_pdf.py');
        const pdfPath = filePath.replace(/\.md$/, '.pdf');
        const settings = vscode.workspace.getConfiguration('mdToPdf');
        const config = {
            keepBlocksTogether: settings.get('keepBlocksTogether'),
            fontScalePreset: settings.get('fontScalePreset'),
            fontScale: settings.get('fontScale'),
            pageBreaks: settings.get('pageBreaks'),
            quoteBar: settings.get('quoteBar'),
            codeBlockBackground: settings.get('codeBlockBackground'),
            imageMaxWidthMm: settings.get('imageMaxWidthMm'),
            imageDpiFallback: settings.get('imageDpiFallback'),
            fontRegularPath: settings.get('fontRegularPath'),
            fontBoldPath: settings.get('fontBoldPath'),
            fontItalicPath: settings.get('fontItalicPath'),
            fontMonoPath: settings.get('fontMonoPath'),
            fontMonoBoldPath: settings.get('fontMonoBoldPath')
        };

        vscode.window.withProgress({
            location: vscode.ProgressLocation.Notification,
            title: 'Converting to PDF...',
            cancellable: false
        }, () => {
            return new Promise((resolve, reject) => {
                execFile(
                    pythonCmd,
                    [scriptPath, filePath],
                    { timeout: 30000, env: { ...process.env, MD_TO_PDF_CONFIG: JSON.stringify(config) } },
                    (error, stdout, stderr) => {
                        if (error) {
                        vscode.window.showErrorMessage(`Błąd: ${error.message}\n${stderr}`);
                        reject(error);
                        return;
                    }
                    const pdfName = path.basename(pdfPath);
                    vscode.window.showInformationMessage(
                        `PDF zapisany: ${pdfName}`,
                        'Open PDF'
                    ).then(selection => {
                        if (selection === 'Open PDF') {
                            const pdfUri = vscode.Uri.file(pdfPath);
                            vscode.env.openExternal(pdfUri);
                        }
                    });
                    resolve();
                });
            });
        });
    });

    context.subscriptions.push(disposable);
}

function deactivate() {}

module.exports = { activate, deactivate };
