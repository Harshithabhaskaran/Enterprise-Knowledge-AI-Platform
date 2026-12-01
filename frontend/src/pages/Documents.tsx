
import { useCallback, useEffect, useRef, useState } from 'react'
import axios from 'axios'
import {
  FileText,
  FileUp,
  UploadCloud,
  RefreshCw,
  Trash2,
  Search,
  CheckCircle2,
  Clock,
  AlertCircle,
  X,
} from 'lucide-react'
import {
  documentService,
  type Document,
} from '../services/documentService'

const MAX_FILE_SIZE = 25 * 1024 * 1024
const ACCEPTED_TYPES = ['.pdf', '.docx', '.txt']

function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

function formatDate(date: string): string {
  return new Date(date).toLocaleString()
}

function getErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const detail = error.response?.data?.detail

    if (typeof detail === 'string' && detail.trim()) {
      return detail
    }

    if (typeof error.message === 'string' && error.message.trim()) {
      return error.message
    }
  }

  if (error instanceof Error && error.message) {
    return error.message
  }

  return fallback
}

function statusIcon(status: string) {
  if (status === 'completed') {
    return <CheckCircle2 size={16} className="text-emerald-600" />
  }

  if (status === 'indexing_failed') {
    return <AlertCircle size={16} className="text-red-500" />
  }

  if (status === 'processing') {
    return <Clock size={16} className="text-amber-500" />
  }

  return <Clock size={16} className="text-slate-400" />
}

function statusLabel(status: string): string {
  if (status === 'completed') return 'Ready'
  if (status === 'indexing_failed') return 'Indexing failed'
  if (status === 'processing') return 'Processing'

  return status.replaceAll('_', ' ')
}

function FolderOpenIcon() {
  return <FileUp size={25} />
}

export default function Documents() {
  const [documents, setDocuments] = useState<Document[]>([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [dragging, setDragging] = useState(false)
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const fileInputRef = useRef<HTMLInputElement>(null)

  const loadDocuments = useCallback(async () => {
    try {
      setError('')

      const result = await documentService.list()

      setDocuments(result)
    } catch (err: unknown) {
      setError(
        getErrorMessage(err, 'Unable to load documents.'),
      )
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true

    Promise.resolve().then(() => {
      if (active) {
        void loadDocuments()
      }
    })

    return () => {
      active = false
    }
  }, [loadDocuments])

  const handleFiles = async (files: FileList | File[]) => {
    const file = Array.from(files)[0]

    if (!file) return

    const extension = `.${file.name.split('.').pop()?.toLowerCase()}`

    if (!ACCEPTED_TYPES.includes(extension)) {
      setError('Unsupported file. Please upload PDF, DOCX or TXT.')
      return
    }

    if (file.size === 0 || file.size > MAX_FILE_SIZE) {
      setError('File must be non-empty and no larger than 25 MB.')
      return
    }

    try {
      setError('')
      setSuccess('')
      setUploading(true)

      await documentService.upload(file)

      setSuccess(`${file.name} uploaded successfully.`)

      await loadDocuments()
    } catch (err: unknown) {
      setError(
        getErrorMessage(err, 'Document upload failed.'),
      )
    } finally {
      setUploading(false)

      if (fileInputRef.current) {
        fileInputRef.current.value = ''
      }
    }
  }

  const handleDelete = async (document: Document) => {
    const confirmed = window.confirm(
      `Delete "${document.filename}"? This action cannot be undone.`,
    )

    if (!confirmed) return

    try {
      setError('')
      setSuccess('')

      await documentService.delete(document.id)

      setSuccess(`${document.filename} deleted successfully.`)

      await loadDocuments()
    } catch (err: unknown) {
      setError(
        getErrorMessage(err, 'Unable to delete document.'),
      )
    }
  }

  const filteredDocuments = documents.filter((document) =>
    document.filename.toLowerCase().includes(search.toLowerCase()),
  )

  const completedCount = documents.filter(
    (document) => document.status === 'completed',
  ).length

  return (
    <div className="space-y-8">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm font-medium text-indigo-600">
            KNOWLEDGE LIBRARY
          </p>

          <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
            Documents
          </h1>

          <p className="mt-2 text-sm text-slate-500">
            Upload and manage your organization's knowledge base.
          </p>
        </div>

        <button
          onClick={() => void loadDocuments()}
          disabled={loading}
          className="flex items-center justify-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-50"
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Total documents</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">
            {documents.length}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Ready for AI search</p>
          <p className="mt-2 text-3xl font-bold text-emerald-600">
            {completedCount}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-sm text-slate-500">Total storage</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">
            {formatFileSize(
              documents.reduce(
                (total, doc) => total + doc.file_size,
                0,
              ),
            )}
          </p>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <AlertCircle size={18} className="mt-0.5 shrink-0" />
          <span className="flex-1">{error}</span>
          <button onClick={() => setError('')} aria-label="Dismiss error">
            <X size={16} />
          </button>
        </div>
      )}

      {success && (
        <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-700">
          <CheckCircle2 size={18} className="mt-0.5 shrink-0" />
          <span className="flex-1">{success}</span>
          <button onClick={() => setSuccess('')} aria-label="Dismiss message">
            <X size={16} />
          </button>
        </div>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-5">
          <h2 className="text-lg font-bold text-slate-900">
            Upload documents
          </h2>

          <p className="mt-1 text-sm text-slate-500">
            Add files to your enterprise knowledge base.
          </p>
        </div>

        <button
          type="button"
          disabled={uploading}
          onClick={() => fileInputRef.current?.click()}
          onDragOver={(event) => {
            event.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault()
            setDragging(false)
            void handleFiles(event.dataTransfer.files)
          }}
          className={`flex min-h-52 w-full flex-col items-center justify-center rounded-2xl border-2 border-dashed p-8 text-center transition ${
            dragging
              ? 'border-indigo-500 bg-indigo-50'
              : 'border-slate-300 bg-slate-50 hover:border-indigo-400 hover:bg-indigo-50/40'
          } disabled:cursor-not-allowed disabled:opacity-60`}
        >
          <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600">
            {uploading ? (
              <RefreshCw size={27} className="animate-spin" />
            ) : (
              <UploadCloud size={27} />
            )}
          </div>

          <p className="font-semibold text-slate-800">
            {uploading
              ? 'Uploading and processing your document...'
              : 'Drop your file here or click to browse'}
          </p>

          <p className="mt-2 text-sm text-slate-500">
            Supported formats: PDF, DOCX and TXT
          </p>

          <p className="mt-1 text-xs text-slate-400">
            Maximum file size: 25 MB
          </p>
        </button>

        <input
          ref={fileInputRef}
          type="file"
          accept=".pdf,.docx,.txt"
          className="hidden"
          disabled={uploading}
          onChange={(event) => {
            if (event.target.files) {
              void handleFiles(event.target.files)
            }
          }}
        />
      </section>

      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col justify-between gap-4 border-b border-slate-100 p-6 sm:flex-row sm:items-center">
          <div>
            <h2 className="text-lg font-bold text-slate-900">
              Your documents
            </h2>

            <p className="mt-1 text-sm text-slate-500">
              Documents available in this workspace.
            </p>
          </div>

          <div className="relative">
            <Search
              size={17}
              className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400"
            />

            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search documents..."
              className="w-full rounded-xl border border-slate-200 py-2.5 pl-10 pr-4 text-sm outline-none transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100 sm:w-64"
            />
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center gap-3 p-12 text-sm text-slate-500">
            <RefreshCw size={18} className="animate-spin" />
            Loading documents...
          </div>
        ) : filteredDocuments.length === 0 ? (
          <div className="flex flex-col items-center justify-center px-6 py-16 text-center">
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100 text-slate-400">
              <FolderOpenIcon />
            </div>

            <h3 className="font-semibold text-slate-800">
              {search ? 'No matching documents' : 'No documents yet'}
            </h3>

            <p className="mt-2 max-w-sm text-sm text-slate-500">
              {search
                ? 'Try searching with a different filename.'
                : 'Upload your first document to start building your AI-powered knowledge base.'}
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {filteredDocuments.map((document) => (
              <div
                key={document.id}
                className="flex flex-col justify-between gap-4 p-5 transition hover:bg-slate-50 sm:flex-row sm:items-center"
              >
                <div className="flex min-w-0 items-center gap-4">
                  <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-50 text-indigo-600">
                    <FileText size={21} />
                  </div>

                  <div className="min-w-0">
                    <p className="truncate font-semibold text-slate-800">
                      {document.filename}
                    </p>

                    <p className="mt-1 text-xs text-slate-500">
                      {formatFileSize(document.file_size)} ·{' '}
                      {formatDate(document.created_at)}
                    </p>
                  </div>
                </div>

                <div className="flex items-center justify-between gap-4 sm:justify-end">
                  <span className="flex items-center gap-2 text-xs font-medium text-slate-600">
                    {statusIcon(document.status)}
                    {statusLabel(document.status)}
                  </span>

                  <button
                    onClick={() => void handleDelete(document)}
                    title="Delete document"
                    aria-label={`Delete ${document.filename}`}
                    className="rounded-lg p-2 text-slate-400 transition hover:bg-red-50 hover:text-red-600"
                  >
                    <Trash2 size={17} />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
