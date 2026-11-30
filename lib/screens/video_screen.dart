import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';
import 'package:webview_flutter_android/webview_flutter_android.dart';
import '../models/post.dart';
import '../widgets/comment_count.dart';

/// Plays a video inside donut4u (YouTube page or a direct video file).
class VideoScreen extends StatefulWidget {
  final Post post;
  const VideoScreen({super.key, required this.post});

  @override
  State<VideoScreen> createState() => _VideoScreenState();
}

class _VideoScreenState extends State<VideoScreen> {
  late final WebViewController _controller;
  bool _loading = true;

  static String? _youtubeId(String url) {
    final m = RegExp(r'(?:v=|youtu\.be/|embed/|shorts/)([0-9A-Za-z_-]{11})')
        .firstMatch(url);
    return m?.group(1);
  }

  static const _okHosts = [
    'youtube.com',
    'youtu.be',
    'google.com',
    'gstatic.com',
    'googlevideo.com',
    'ytimg.com',
    'googleapis.com',
    'youtube-nocookie.com',
  ];

  static bool _allowed(String url) {
    if (url.startsWith('about:') || url.startsWith('data:') || url.startsWith('blob:')) {
      return true;
    }
    final host = Uri.tryParse(url)?.host.toLowerCase() ?? '';
    return _okHosts.any((h) => host == h || host.endsWith('.$h'));
  }

  @override
  void initState() {
    super.initState();
    final src = widget.post.sourceUrl ?? '';
    final id = _youtubeId(src);

    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(Colors.black)
      ..setNavigationDelegate(
        NavigationDelegate(
          onPageFinished: (_) {
            if (mounted) setState(() => _loading = false);
          },
          onNavigationRequest: (request) {
            if (!request.isMainFrame) return NavigationDecision.navigate;
            return _allowed(request.url)
                ? NavigationDecision.navigate
                : NavigationDecision.prevent;
          },
        ),
      );

    // Let the video start by itself on Android.
    final platform = _controller.platform;
    if (platform is AndroidWebViewController) {
      platform.setMediaPlaybackRequiresUserGesture(false);
    }

    if (id != null) {
      // The normal YouTube mobile page plays almost every video.
      _controller.loadRequest(Uri.parse('https://m.youtube.com/watch?v=$id'));
    } else {
      final html = '''
<!doctype html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>html,body{margin:0;height:100%;background:#000}
video{width:100%;height:100%}</style>
</head><body>
<video src="$src" controls autoplay playsinline></video>
</body></html>''';
      _controller.loadHtmlString(html);
    }
  }

  @override
  Widget build(BuildContext context) {
    final post = widget.post;
    return Scaffold(
      appBar: AppBar(title: Text(post.topic)),
      body: Column(
        children: [
          Expanded(
            child: Stack(
              children: [
                WebViewWidget(controller: _controller),
                if (_loading)
                  const Center(child: CircularProgressIndicator()),
              ],
            ),
          ),
          Container(
            width: double.infinity,
            padding: const EdgeInsets.fromLTRB(14, 8, 14, 10),
            decoration: BoxDecoration(
              color: Theme.of(context).colorScheme.surface,
              border: Border(top: BorderSide(color: Colors.grey.shade300)),
            ),
            child: Row(
              children: [
                Expanded(
                  child: Text(
                    post.title,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w600),
                  ),
                ),
                const SizedBox(width: 10),
                CommentCount(post: post),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
