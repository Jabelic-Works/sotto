import Foundation
import HuggingFace
import MLX
import MLXHuggingFace
import MLXLLM
import MLXLMCommon
import Tokenizers

struct NativeMLXTranslationEngine: TranslationEngine {
    static let defaultModelID = "mlx-community/translategemma-4b-it-4bit_immersive-translate"

    private let modelProvider: NativeMLXModelProvider

    init(modelID: String = Self.defaultModelID) {
        self.modelProvider = NativeMLXModelProvider(modelID: modelID)
    }

    func prepare() async throws {
        _ = try await modelProvider.container()
    }

    func unload() async {
        await modelProvider.unload()
    }

    func translate(_ source: String, targetLanguage: String) async throws -> String {
        let container = try await modelProvider.container()
        let session = ChatSession(
            container,
            generateParameters: GenerateParameters(
                maxTokens: maxTokens(for: source),
                temperature: 0
            )
        )

        let route = TranslationRoute.resolve(source: source, preferredTarget: targetLanguage)
        let prompt = TranslationPromptBuilder.naturalPrompt(
            source: source,
            targetLanguageCode: route.targetCode
        )
        let content = try await session.respond(to: prompt)
        let cleanedContent = TranslationOutputCleaner.clean(content)
        guard !cleanedContent.isEmpty else {
            throw TranslationError.emptyResponse
        }

        return cleanedContent
    }

    private func maxTokens(for source: String) -> Int {
        // Translation output length tracks input length; keep a generous ceiling
        // so longer selections are not truncated mid-sentence.
        min(max(512, source.count * 2), 4096)
    }
}

private actor NativeMLXModelProvider {
    private let modelID: String
    private var cachedContainer: ModelContainer?
    private var loadingTask: Task<ModelContainer, Error>?

    init(modelID: String) {
        self.modelID = modelID
    }

    func container() async throws -> ModelContainer {
        if let cachedContainer {
            return cachedContainer
        }

        if let loadingTask {
            return try await loadingTask.value
        }

        let modelID = modelID
        let loadingTask = Task<ModelContainer, Error> {
            try await LLMModelFactory.shared.loadContainer(
                from: #hubDownloader(),
                using: #huggingFaceTokenizerLoader(),
                configuration: ModelConfiguration(id: modelID)
            )
        }
        self.loadingTask = loadingTask

        do {
            let container = try await loadingTask.value
            cachedContainer = container
            self.loadingTask = nil
            return container
        } catch {
            self.loadingTask = nil
            throw error
        }
    }

    /// Drops the loaded model and returns its buffers to the OS. The model
    /// weights are ~2.4 GB; holding them resident while idle makes Sotto a prime
    /// target for the macOS memory-pressure killer (jetsam). The next
    /// `container()` call reloads lazily.
    func unload() {
        guard cachedContainer != nil else { return }
        cachedContainer = nil
        MLX.Memory.clearCache()
    }
}
