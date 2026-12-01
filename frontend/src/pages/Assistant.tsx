
import { useEffect, useRef, useState, type FormEvent } from 'react'
import axios from 'axios'
import {
  Bot,
  Send,
  Sparkles,
  User,
  FileText,
  Loader2,
  AlertCircle,
  RotateCcw,
  ChevronDown,
} from 'lucide-react'
import {
  chatService,
  type ChatCitation,
} from '../services/chatService'
import {
  documentService,
  type Document,
} from '../services/documentService'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  citations?: ChatCitation[]
}

const suggestions = [
  'Summarize the uploaded document.',
  'What are the key points in this document?',
  'Explain the most important concepts.',
  'What conclusions can we draw from this document?',
]

function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    return (
      error.response?.data?.detail ||
      error.message ||
      'Unable to complete your request. Please try again.'
    )
  }

  if (error instanceof Error) {
    return error.message
  }

  return 'Unable to get an answer. Please try again.'
}

export default function Assistant() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const [documents, setDocuments] = useState<Document[]>([])
  const [selectedDocumentId, setSelectedDocumentId] = useState('')
  const [documentsLoading, setDocumentsLoading] = useState(true)
  const [documentsError, setDocumentsError] = useState('')

  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let active = true

    const loadDocuments = async () => {
      setDocumentsLoading(true)
      setDocumentsError('')

      try {
        const result = await documentService.list()

        if (active) {
          setDocuments(
            result.filter(
              (document) => document.status === 'completed',
            ),
          )
        }
      } catch (err: unknown) {
        if (active) {
          setDocumentsError(getErrorMessage(err))
        }
      } finally {
        if (active) {
          setDocumentsLoading(false)
        }
      }
    }

    void loadDocuments()

    return () => {
      active = false
    }
  }, [])

  const scrollToBottom = () => {
    requestAnimationFrame(() => {
      bottomRef.current?.scrollIntoView({
        behavior: 'smooth',
        block: 'end',
      })
    })
  }

  const sendMessage = async (
    event?: FormEvent<HTMLFormElement>,
    suggestedQuestion?: string,
  ) => {
    event?.preventDefault()

    const query = (suggestedQuestion ?? input).trim()

    if (!query || loading) return

    const userMessage: Message = {
      id: crypto.randomUUID(),
      role: 'user',
      content: query,
    }

    setMessages((previous) => [...previous, userMessage])
    setInput('')
    setError('')
    setLoading(true)
    scrollToBottom()

    try {
      const response = await chatService.ask(
        query,
        5,
        selectedDocumentId || null,
      )

      const assistantMessage: Message = {
        id: crypto.randomUUID(),
        role: 'assistant',
        content: response.answer,
        citations: response.citations,
      }

      setMessages((previous) => [
        ...previous,
        assistantMessage,
      ])
    } catch (err: unknown) {
      setError(getErrorMessage(err))
    } finally {
      setLoading(false)
      scrollToBottom()
    }
  }

  const clearConversation = () => {
    if (loading) return

    setMessages([])
    setError('')
    setInput('')
  }

  return (
    <div className="flex min-h-[calc(100vh-9rem)] flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-100 p-5 md:p-6">
        <div className="flex items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-lg shadow-indigo-200">
            <Bot size={25} />
          </div>

          <div>
            <h1 className="font-bold text-slate-900">
              Enterprise AI Assistant
            </h1>

            <p className="mt-1 flex items-center gap-1.5 text-xs text-emerald-600">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Knowledge workspace connected
            </p>
          </div>
        </div>

        <button
          onClick={clearConversation}
          disabled={loading || messages.length === 0}
          className="flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-500 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          <RotateCcw size={15} />
          <span className="hidden sm:inline">New chat</span>
        </button>
      </div>

      <div className="border-b border-slate-100 bg-white px-5 py-4 md:px-6">
        <label
          htmlFor="document-selector"
          className="mb-2 block text-xs font-semibold uppercase tracking-wide text-slate-500"
        >
          Search scope
        </label>

        <div className="relative max-w-xl">
          <FileText
            size={17}
            className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-indigo-500"
          />

          <select
            id="document-selector"
            value={selectedDocumentId}
            onChange={(event) => setSelectedDocumentId(event.target.value)}
            disabled={documentsLoading || loading}
            className="w-full appearance-none rounded-xl border border-slate-200 bg-slate-50 py-3 pl-10 pr-10 text-sm text-slate-700 outline-none transition focus:border-indigo-400 focus:ring-2 focus:ring-indigo-100 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <option value="">All documents</option>

            {documents.map((document) => (
              <option key={document.id} value={document.id}>
                {document.filename}
              </option>
            ))}
          </select>

          <ChevronDown
            size={17}
            className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-slate-400"
          />
        </div>

        <p className="mt-2 text-xs text-slate-400">
          {documentsLoading
            ? 'Loading workspace documents...'
            : selectedDocumentId
              ? 'Questions will be answered using the selected document.'
              : 'Questions will search across all completed workspace documents.'}
        </p>

        {documentsError && (
          <p className="mt-2 flex items-center gap-2 text-xs text-red-600">
            <AlertCircle size={14} />
            Unable to load documents: {documentsError}
          </p>
        )}
      </div>

      <div className="flex-1 space-y-6 overflow-y-auto bg-slate-50/70 p-5 md:p-8">
        {messages.length === 0 ? (
          <div className="flex min-h-[420px] flex-col items-center justify-center text-center">
            <div className="mb-5 flex h-16 w-16 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600">
              <Sparkles size={30} />
            </div>

            <h2 className="text-2xl font-bold text-slate-900">
              Ask your knowledge base
            </h2>

            <p className="mt-3 max-w-md text-sm leading-6 text-slate-500">
              Ask questions about your uploaded documents.
              Your AI assistant retrieves relevant information
              and provides answers with source references.
            </p>

            <div className="mt-8 grid w-full max-w-2xl gap-3 sm:grid-cols-2">
              {suggestions.map((suggestion) => (
                <button
                  key={suggestion}
                  onClick={() => void sendMessage(undefined, suggestion)}
                  disabled={loading}
                  className="rounded-xl border border-slate-200 bg-white p-4 text-left text-sm font-medium text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50/50 disabled:opacity-50"
                >
                  <Sparkles
                    size={16}
                    className="mb-3 text-indigo-500"
                  />
                  {suggestion}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((message) => (
            <div
              key={message.id}
              className={`flex gap-3 ${
                message.role === 'user'
                  ? 'flex-row-reverse'
                  : 'flex-row'
              }`}
            >
              <div
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl ${
                  message.role === 'user'
                    ? 'bg-slate-800 text-white'
                    : 'bg-indigo-600 text-white'
                }`}
              >
                {message.role === 'user' ? (
                  <User size={18} />
                ) : (
                  <Bot size={18} />
                )}
              </div>

              <div
                className={`max-w-[85%] rounded-2xl p-4 shadow-sm md:max-w-[75%] ${
                  message.role === 'user'
                    ? 'bg-indigo-600 text-white'
                    : 'border border-slate-200 bg-white text-slate-800'
                }`}
              >
                <p className="whitespace-pre-wrap text-sm leading-7">
                  {message.content}
                </p>

                {message.role === 'assistant' &&
                  message.citations &&
                  message.citations.length > 0 && (
                    <div className="mt-5 border-t border-slate-100 pt-4">
                      <p className="mb-3 flex items-center gap-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                        <FileText size={15} />
                        Sources
                      </p>

                      <div className="space-y-2">
                        {message.citations.map((citation, index) => (
                          <div
                            key={`${citation.chunk_id}-${index}`}
                            className="rounded-lg bg-slate-50 p-3"
                          >
                            <div className="flex items-center gap-2 text-sm font-medium text-slate-700">
                              <FileText
                                size={15}
                                className="shrink-0 text-indigo-500"
                              />
                              <span className="break-all">
                                {citation.filename}
                              </span>
                            </div>

                            <p className="mt-1 text-xs text-slate-400">
                              Chunk {citation.chunk_index + 1}
                              {' · '}
                              {citation.retrieval_sources.join(', ')}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
              </div>
            </div>
          ))
        )}

        {loading && (
          <div className="flex items-start gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white">
              <Bot size={18} />
            </div>

            <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-4 text-sm text-slate-500 shadow-sm">
              <Loader2
                size={17}
                className="animate-spin text-indigo-600"
              />
              Searching your knowledge base and generating an answer...
            </div>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            <AlertCircle size={18} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={(event) => void sendMessage(event)}
        className="border-t border-slate-100 bg-white p-4 md:p-6"
      >
        <div className="mx-auto flex max-w-4xl items-end gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-2 transition focus-within:border-indigo-400 focus-within:ring-2 focus-within:ring-indigo-100">
          <textarea
            value={input}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (
                event.key === 'Enter' &&
                !event.shiftKey &&
                !event.nativeEvent.isComposing
              ) {
                event.preventDefault()
                event.currentTarget.form?.requestSubmit()
              }
            }}
            placeholder="Ask anything about your documents..."
            rows={1}
            maxLength={5000}
            disabled={loading}
            className="max-h-36 min-h-11 flex-1 resize-y bg-transparent px-3 py-3 text-sm text-slate-800 outline-none placeholder:text-slate-400 disabled:opacity-50"
          />

          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-indigo-600 text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            aria-label="Send message"
          >
            <Send size={18} />
          </button>
        </div>

        <p className="mt-3 text-center text-xs text-slate-400">
          AI-generated responses may contain errors. Verify important information against the cited sources.
        </p>
      </form>
    </div>
  )
}
