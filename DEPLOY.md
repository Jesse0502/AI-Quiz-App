# 🚀 Deploying to Railway

This project is ready for one-click deployment on Railway.

## Prerequisites

1.  **GitHub Account**: To connect your repository.
2.  **Railway Account**: Sign up at [railway.app](https://railway.app).
3.  **Qdrant Cloud Account**: You need a cloud vector database since local files on Railway are ephemeral (deleted on restart).
    *   Sign up at [cloud.qdrant.io](https://cloud.qdrant.io) (Free tier available).
    *   Create a Cluster.
    *   Get your **Cluster URL** and **API Key**.
4.  **xAI (Grok) API Key**: Or Groq key if you reverted.

## Deployment Steps

1.  **Push your code to GitHub**.
2.  **New Project on Railway**:
    *   Click "New Project" -> "Deploy from GitHub repo".
    *   Select this repository.
3.  **Add Variables**:
    *   Go to the "Variables" tab in your Railway project dashboard.
    *   Add the following variables (Copy them from your local `.env` or create new ones):

    | Variable Name | Value Description |
    | :--- | :--- |
    | `XAI_API_KEY` | Your xAI Grok API Key (starts with `xai-...`) |
    | `QDRANT_URL` | Your Qdrant Cloud URL (e.g. `https://xyz.us-east.aws.cloud.qdrant.io:6333`) |
    | `QDRANT_API_KEY` | Your Qdrant Cloud API Key |
    | `QDRANT_COLLECTION_NAME` | `books_collection_minilm` |
    | `TOKENIZERS_PARALLELISM` | `false` |

4.  **Deploy**:
    *   Railway typically auto-deploys when you add variables. If not, click "Deploy".

## Notes on Persistence

*   **Documents**: Any PDF you upload via the UI will be saved to the temporary filesystem. **They will disappear if the app restarts or redeploys.**
*   **Vectors**: The actual "knowledge" (vectors) is stored in Qdrant Cloud, so the **Quiz functionality will still work** for previously ingested files even if the PDF file is gone from the server disk (though the "Source" link might fail to open the PDF view).
*   **Fixing Persistence**: To keep PDFs permanently, you would need to add a [Railway Volume](https://docs.railway.app/reference/volumes) and mount it to `/app/src/documents`.

## Troubleshooting

*   **Build Failed?**: Check the "Build Logs". Nixpacks usually handles Python setup automatically.
*   **App Crashing?**: Check "Deploy Logs". Ensure all API keys are correct.

