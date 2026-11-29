import 'package:flutter/material.dart';
import 'package:webview_flutter/webview_flutter.dart';
import '../models/post.dart';
import '../widgets/comment_count.dart';

/// Plays a video inside donut4u (YouTube or a direct video file).
class VideoScreen extends StatefulWidget {
  final Post post;
  const VideoScreen({super.key, required this.post});

  @override
  State<VideoScreen> createState() => _VideoScreenState();
}

class _VideoScreenState extends State<VideoScreen> {
  late final WebViewController _controller;

  static String? _youtubeId(String url) {
    final m = RegExp(r'(?:v=|youtu\.be/|embed/|shorts/)([0-9A-Za-z_-]{11})').firstMatch(url);
    return m?.group(1);
  }

  @override
  void initState() {
    super.initState();
    final src = widget.post.sourceUrl ?? '';
    final id = _youtubeId(src);
    final String html;
    if (id != null) {
      html = '''
<!doctype html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>html,body{margin:0;height:100%;background:#000}
iframe{position:absolute;top:0;left:0;width:100%;height:100%;border:0}</style>
</head><body>
<iframe src="https://www.youtube.com/embed/$id?autoplay=1&playsinline=1&rel=0&modestbranding=1"
 allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>
</body></html>''';
    } else {
      html = '''
<!doctype html><html><head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>html,body{margin:0;height:100%;background:#000}
video{width:100%;height:100%}</style>
</head><body>
<video src="$src" controls autoplay playsinline></video>
</body></html>''';
    }

    _controller = WebViewController()
      ..setJavaScriptMode(JavaScriptMode.unrestricted)
      ..setBackgroundColor(Colors.black)
      ..setNavigationDelegate(
        NavigationDelegate(
          onNavigationRequest: (request) {
            if (!request.isMainFrame) return NavigationDecision.navigate;
            final u = request.url;
            final ok = u.startsWith('about:') ||
                u.startsWith('data:') ||
                u.startsWith('https://www.youtube.com') ||
                u.startsWith('https://www.youtube-nocookie.com');
            return ok ? NavigationDecision.navigate : NavigationDecision.prevent;
          },
        ),
      )
      ..loadHtmlString(html, baseUrl: 'https://www.youtube.com');
  }

  @override
  Widget build(BuildContext context) {
    final post = widget.post;
    return Scaffold(
      appBar: AppBar(title: Text(post.topic)),
      body: Column(
        children: [
          AspectRatio(
            aspectRatio: 16 / 9,
            child: WebViewWidget(controller: _controller),
          ),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(14),
              children: [
                Text(post.title,
                    style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
                if ((post.sourceName ?? '').isNotEmpty) ...[
                  const SizedBox(height: 6),
                  Text(post.sourceName!,
                      style: TextStyle(fontSize: 12, color: Colors.grey.shade600)),
                ],
                if (post.body.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Text(post.body, style: const TextStyle(fontSize: 14, height: 1.35)),
                ],
                const SizedBox(height: 10),
                CommentCount(post: post, bigButton: true),
              ],
            ),
          ),
        ],
      ),
    );
  }
}
